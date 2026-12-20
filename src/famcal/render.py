from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import cache
from math import ceil, floor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from famcal.agenda import Event

WIDTH, HEIGHT = 800, 480
# The panel hangs in portrait; the picture is drawn upright and turned for the landscape controller.
PORTRAIT = (HEIGHT, WIDTH)
ROTATION = 90

# The seven inks of the Waveshare 7.3" (F) panel, as its driver's getbuffer() quantizes them.
PALETTE = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "red": (255, 0, 0),
    "yellow": (255, 255, 0),
    "orange": (255, 128, 0),
}
BLACK, WHITE, RED = PALETTE["black"], PALETTE["white"], PALETTE["red"]

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
MONTH_NAMES = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]  # fmt: skip
DAYS = 7

# Looks of the first iPod: Arial, a title bar over a double rule, thin rules, an inverted selection.
TITLE_HEIGHT = 28
DAY_HEADER = 18
HEADER_BOTTOM = TITLE_HEIGHT + DAY_HEADER
AXIS = 18  # hour labels left of the days
FRAME = 2  # every all-day event frames its days with a ring this wide
SIZE, STEP = 11, 14  # type size, height of an all-day line
LINE = 12  # line height inside an appointment
RADIUS = 3
HOUR_RULE = (5, 3)  # dashes of 3 pixels, gaps of 2
EARLIEST, LATEST = 7, 20  # hours always shown; earlier or later appointments widen them
# Light inks get black text and a black edge so they hold on a light background.
LIGHT = {"yellow"}

FONTS = Path(__file__).resolve().parents[2] / "fonts"


@cache
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONTS / "arial" / ("Arialbd.TTF" if bold else "Arial.TTF")
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: bin/setup fetches Arial")
    return ImageFont.truetype(str(path), size)


def _cap() -> int:
    return -_font(SIZE).getbbox("H", anchor="ls")[1]


def _centred(height: int) -> int:
    """Baseline offset that centres capitals in a band of `height` pixels."""
    return (height + _cap() + 1) // 2


@dataclass(frozen=True)
class Band:
    """An all-day event, or one lasting a day or longer: a line on top and a frame around its days."""

    event: Event
    lane: int
    first: int
    last: int
    label: str


@dataclass(frozen=True)
class Block:
    """An appointment on one day, from `start` to `end` in hours since that day's midnight."""

    event: Event
    column: int
    start: float
    end: float
    slot: int = 0
    slots: int = 1


@dataclass(frozen=True)
class Layout:
    today: date
    bands: tuple[Band, ...]
    blocks: tuple[Block, ...]
    first_hour: int
    last_hour: int

    @property
    def days(self) -> list[date]:
        return [self.today + timedelta(days=column) for column in range(DAYS)]

    @property
    def lanes(self) -> int:
        return max((band.lane + 1 for band in self.bands), default=0)

    def x(self, column: int) -> int:
        """The rule left of the column; column DAYS is the right screen edge."""
        return AXIS + round(column * (PORTRAIT[0] - AXIS) / DAYS)

    def week_break(self, column: int) -> bool:
        return column > 0 and self.days[column].weekday() == 0

    def inner(self, column: int) -> tuple[int, int]:
        left = self.x(column) + (3 if self.week_break(column) else 1)
        return left, self.x(column + 1) - 1

    def depth(self, column: int) -> int:
        rings = max((band.lane + 1 for band in self.bands if band.first <= column <= band.last), default=0)
        return rings * FRAME

    def content(self, column: int) -> tuple[int, int]:
        left, right = self.inner(column)
        depth = self.depth(column)
        return left + depth + 1, right - depth - 1

    def lane_top(self, lane: int) -> int:
        return HEADER_BOTTOM + 3 + lane * STEP

    @property
    def time_top(self) -> int:
        return self.lane_top(self.lanes) + (2 if self.lanes else 0)

    @property
    def time_bottom(self) -> int:
        return PORTRAIT[1] - 2 - self.lanes * FRAME

    def y(self, hours: float) -> int:
        span = self.last_hour - self.first_hour
        return self.time_top + round((hours - self.first_hour) * (self.time_bottom - self.time_top) / span)

    def block_box(self, block: Block) -> tuple[int, int, int, int]:
        left, right = self.content(block.column)
        width = right - left + 1
        x0 = left + round(block.slot * width / block.slots)
        x1 = left + round((block.slot + 1) * width / block.slots) - 1 - (block.slot < block.slots - 1)
        top = self.y(block.start)
        return x0, top, x1, max(self.y(block.end) - 1, top + LINE)


def layout(today: date, events: list[Event]) -> Layout:
    days = [today + timedelta(days=column) for column in range(DAYS)]
    long = [e for e in events if _long(e) and e.first_day <= days[-1] and e.last_day >= today]
    bands = _lanes(long, today)
    segments = _segments([e for e in events if not _long(e)], days)
    first_hour = min([EARLIEST] + [floor(block.start) for block in segments])
    last_hour = max([LATEST] + [ceil(block.end) for block in segments])
    plain = Layout(today, tuple(bands), tuple(segments), first_hour, last_hour)
    # A short appointment is drawn one line high at least, so it shares the width with what it then touches.
    shortest = (LINE + 1) * (last_hour - first_hour) / (plain.time_bottom - plain.time_top)
    return Layout(today, tuple(bands), tuple(_slots(segments, shortest)), first_hour, last_hour)


def _long(event: Event) -> bool:
    return event.all_day or event.end - event.start >= timedelta(days=1)


def _lanes(events: list[Event], today: date) -> list[Band]:
    """Every long event keeps one lane through the week."""
    spans = [
        (event, max(0, (event.first_day - today).days), min(DAYS - 1, (event.last_day - today).days))
        for event in events
    ]
    placed: list[Band] = []
    for event, first, last in sorted(spans, key=lambda span: (span[1], span[1] - span[2], span[0].title)):
        lane = 0
        while any(band.lane == lane and band.first <= last and first <= band.last for band in placed):
            lane += 1
        starts_shown = event.first_day >= today
        label = event.title if event.all_day or not starts_shown else f"{event.start:%H:%M} {event.title}"
        placed.append(Band(event, lane, first, last, label))
    return placed


def _hours(moment: datetime) -> float:
    return moment.hour + moment.minute / 60


def _segments(events: list[Event], days: list[date]) -> list[Block]:
    segments = []
    for column, day in enumerate(days):
        for event in events:
            if not event.on(day):
                continue
            start = 0.0 if event.start.date() < day else _hours(event.start)
            end = 24.0 if event.end.date() > day else _hours(event.end)
            segments.append(Block(event, column, start, max(start, end)))
    return segments


def _slots(segments: list[Block], shortest: float) -> list[Block]:
    """Appointments that overlap split their day's width; each cluster of overlaps gets as many slots as it needs."""
    placed = []
    for column in range(DAYS):
        day = sorted(
            (block for block in segments if block.column == column),
            key=lambda block: (block.start, -block.end, block.event.title),
        )
        cluster: list[tuple[Block, int]] = []
        slot_ends: list[float] = []
        for block in day:
            end = max(block.end, block.start + shortest)
            if cluster and block.start >= max(slot_ends):
                placed += [_with_slot(b, slot, len(slot_ends)) for b, slot in cluster]
                cluster, slot_ends = [], []
            slot = next((i for i, taken in enumerate(slot_ends) if taken <= block.start), len(slot_ends))
            if slot == len(slot_ends):
                slot_ends.append(end)
            else:
                slot_ends[slot] = end
            cluster.append((block, slot))
        placed += [_with_slot(b, slot, len(slot_ends)) for b, slot in cluster]
    return placed


def _with_slot(block: Block, slot: int, slots: int) -> Block:
    return Block(block.event, block.column, block.start, block.end, slot, slots)


def render(today: date, events: list[Event]) -> Image.Image:
    image = render_portrait(today, events).rotate(ROTATION, expand=True)
    assert image.size == (WIDTH, HEIGHT)
    return image


def render_portrait(today: date, events: list[Event]) -> Image.Image:
    plan = layout(today, events)
    image = Image.new("RGB", PORTRAIT, WHITE)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"
    width, height = PORTRAIT

    for column, day in enumerate(plan.days):
        left, right = plan.inner(column)
        if day.weekday() >= 5:
            # Every fourth pixel red: a light pink the panel can show.
            image.paste(_dither(right - left + 1, height - TITLE_HEIGHT - 1), (left, TITLE_HEIGHT + 1))
    left, right = plan.inner(0)
    # The iPod's selection bar, in red: today is always the first day.
    draw.rectangle((left, TITLE_HEIGHT + 1, right, HEADER_BOTTOM - 1), fill=RED)

    _hour_rules(draw, plan)
    _title(draw, plan)
    draw.line((0, HEADER_BOTTOM, width, HEADER_BOTTOM), fill=BLACK)
    for column in range(DAYS):
        x = plan.x(column)
        draw.line((x, TITLE_HEIGHT, x, height), fill=BLACK)
        if plan.week_break(column):
            draw.line((x + 2, TITLE_HEIGHT, x + 2, height), fill=BLACK)
    for column, day in enumerate(plan.days):
        _day_header(draw, plan, column, day)

    for band in plan.bands:
        _frame(draw, plan, band)
    for band in plan.bands:
        left, right = plan.content(band.first)[0], plan.content(band.last)[1]
        _all_day_line(draw, (left, plan.lane_top(band.lane), right), band)
    for block in plan.blocks:
        _appointment(draw, plan.block_box(block), block, plan.days[block.column])
    return image


def _title(draw, plan: Layout) -> None:
    first, last = plan.days[0], plan.days[-1]
    if first.month == last.month:
        title = f"{MONTH_NAMES[first.month - 1]} {first.year}"
    elif first.year == last.year:
        title = f"{MONTH_NAMES[first.month - 1]} – {MONTH_NAMES[last.month - 1]} {last.year}"
    else:
        title = f"{MONTH_NAMES[first.month - 1]} {first.year} – {MONTH_NAMES[last.month - 1]} {last.year}"
    width = PORTRAIT[0]
    draw.text((width // 2, TITLE_HEIGHT - 9), title, font=_font(16, bold=True), fill=BLACK, anchor="ms")
    draw.line((0, TITLE_HEIGHT - 4, width, TITLE_HEIGHT - 4), fill=BLACK)
    draw.line((0, TITLE_HEIGHT - 2, width, TITLE_HEIGHT - 2), fill=BLACK)


def _hour_rules(draw, plan: Layout) -> None:
    font = _font(SIZE)
    for hour in range(plan.first_hour, plan.last_hour):
        y = plan.y(hour)
        for x in range(AXIS, PORTRAIT[0]):
            if (x - AXIS) % HOUR_RULE[0] < HOUR_RULE[1]:
                draw.point((x, y), fill=BLACK)
        draw.text((AXIS - 3, y + 1), str(hour), font=font, fill=BLACK, anchor="ra")


def _day_header(draw, plan: Layout, column: int, day: date) -> None:
    weekday = WEEKDAYS[day.weekday()]
    label = f"{weekday} {day.day}" if day.day != 1 else f"{weekday} 1. {MONTHS[day.month - 1]}"
    heading = _font(SIZE, bold=True)
    left, right = plan.content(column)
    baseline = TITLE_HEIGHT + 1 + _centred(DAY_HEADER)
    if column == 0:
        draw.text((left + 2, baseline), label, font=heading, fill=WHITE, anchor="ls")
        if heading.getlength(label + " >") < right - left - 4:
            draw.text((right - 2, baseline), ">", font=heading, fill=WHITE, anchor="rs")
        return
    if day.weekday() >= 5:
        draw.rectangle(
            (left, TITLE_HEIGHT + 2, left + heading.getlength(label) + 3, HEADER_BOTTOM - 2), fill=WHITE
        )
    draw.text((left + 2, baseline), label, font=heading, fill=BLACK, anchor="ls")


def _frame(draw, plan: Layout, band: Band) -> None:
    inset = band.lane * FRAME
    left = plan.inner(band.first)[0] + inset
    right = plan.inner(band.last)[1] - inset
    box = (left, TITLE_HEIGHT + 1 + inset, right, PORTRAIT[1] - 1 - inset)
    draw.rectangle(box, outline=PALETTE[band.event.color], width=FRAME)


def _all_day_line(draw, where, band: Band) -> None:
    left, top, right = where
    ink, edge = _inks(band.event.color)
    bold = _font(SIZE, bold=True)
    draw.rounded_rectangle(
        (left, top, right, top + STEP - 2), RADIUS, fill=PALETTE[band.event.color], outline=edge
    )
    label = _fit(band.label, bold, right - left - 5)
    draw.text((left + 3, top + _centred(STEP - 2)), label, font=bold, fill=ink, anchor="ls")


def _appointment(draw, box, block: Block, day: date) -> None:
    x0, y0, x1, y1 = box
    ink, edge = _inks(block.event.color)
    draw.rounded_rectangle(box, RADIUS, fill=PALETTE[block.event.color], outline=edge)
    regular, bold = _font(SIZE), _font(SIZE, bold=True)
    width = x1 - x0 - 4
    baseline = y0 + 2 + _cap()
    rows = (y1 - baseline - 2) // LINE + 1
    if rows <= 1:
        draw.text((x0 + 2, baseline), _fit(block.event.title, bold, width), font=bold, fill=ink, anchor="ls")
        return
    first = f"{block.event.start:%H:%M}" if block.event.start.date() == day else "…"
    draw.text((x0 + 2, baseline), _fit(first, bold, width), font=bold, fill=ink, anchor="ls")
    for row, text in enumerate(_wrap(block.event.title, regular, width, rows - 1), start=1):
        draw.text((x0 + 2, baseline + row * LINE), text, font=regular, fill=ink, anchor="ls")


def _inks(color: str):
    if color in LIGHT:
        return BLACK, BLACK
    return WHITE, None


@cache
def _dither(width: int, height: int) -> Image.Image:
    tile = Image.new("RGB", (width, height), WHITE)
    pixels = tile.load()
    for y in range(0, height, 2):
        for x in range(y // 2 % 2, width, 2):
            pixels[x, y] = RED
    return tile


def _wrap(text: str, font, width: float, rows: int) -> list[str]:
    """Breaks at spaces; a word wider than a line and the last row end in … when text is left."""
    words = text.split()
    lines: list[str] = []
    while words and len(lines) < rows:
        line = _fit(words.pop(0), font, width)
        while words and font.getlength(f"{line} {words[0]}") <= width:
            line = f"{line} {words.pop(0)}"
        lines.append(line)
    if words and lines:
        lines[-1] = _fit(f"{lines[-1]} {' '.join(words)}", font, width)
    return lines


def _fit(text: str, font, width: float) -> str:
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"
