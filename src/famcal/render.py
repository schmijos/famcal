from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from famcal.agenda import agenda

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
WEEKS = 3

# Looks of the first iPod: Arial, a title bar over a double rule, thin list rules, an inverted selection.
TITLE_HEIGHT = 28
WEEK_HEADER = 20
GRID_TOP = TITLE_HEIGHT + WEEK_HEADER
DAY_HEADER = 18
INSET = 6
COLUMN_RULE = 3  # line, gap, line at each week's left edge
JOIN_LEFT = COLUMN_RULE
TODAY_FRAME = 2
DAY_RULE = (5, 3)  # dashes of 3 pixels, gaps of 2
SIZE, STEP = 11, 14
RADIUS = 3
# Light chips get a black edge so they hold on a light background.
LIGHT = {"yellow"}

FONTS = Path(__file__).resolve().parents[2] / "fonts"


@cache
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONTS / "arial" / ("Arialbd.TTF" if bold else "Arial.TTF")
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: bin/setup fetches Arial")
    return ImageFont.truetype(str(path), size)


def _centred(height: int) -> int:
    """Baseline offset that centres capitals in a band of `height` pixels."""
    cap = -_font(SIZE).getbbox("H", anchor="ls")[1]
    return (height + cap + 1) // 2


def first_day(today: date) -> date:
    return today - timedelta(days=today.weekday())


def cell_box(index: int) -> tuple[int, int, int, int]:
    """Cell of day `index` counted from this week's Monday, in the upright portrait picture."""
    assert 0 <= index < 7 * WEEKS, f"cell {index} outside the grid"
    week, weekday = divmod(index, 7)
    width, height = PORTRAIT
    return (
        round(week * (width - 1) / WEEKS),
        GRID_TOP + round(weekday * (height - 1 - GRID_TOP) / 7),
        round((week + 1) * (width - 1) / WEEKS),
        GRID_TOP + round((weekday + 1) * (height - 1 - GRID_TOP) / 7),
    )


def render(today: date, events: list) -> Image.Image:
    image = render_portrait(today, events).rotate(ROTATION, expand=True)
    assert image.size == (WIDTH, HEIGHT)
    return image


def render_portrait(today: date, events: list) -> Image.Image:
    image = Image.new("RGB", PORTRAIT, WHITE)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"
    width, height = PORTRAIT

    title = f"{MONTH_NAMES[today.month - 1]} {today.year}"
    draw.text((width // 2, TITLE_HEIGHT - 9), title, font=_font(16, bold=True), fill=BLACK, anchor="ms")
    draw.line((0, TITLE_HEIGHT - 4, width, TITLE_HEIGHT - 4), fill=BLACK)
    draw.line((0, TITLE_HEIGHT - 2, width, TITLE_HEIGHT - 2), fill=BLACK)

    start = first_day(today)
    for week in range(WEEKS):
        monday = start + timedelta(days=7 * week)
        x0, _, x1, _ = cell_box(week * 7)
        draw.text(
            ((x0 + x1) // 2, GRID_TOP - 6),
            _week_title(monday),
            font=_font(SIZE, bold=True),
            fill=BLACK,
            anchor="ms",
        )
        _week(image, draw, week, monday, today, events)

    draw.line((0, GRID_TOP, width, GRID_TOP), fill=BLACK)
    for week in range(1, WEEKS):
        x = cell_box(week * 7)[0]
        draw.line((x + 1, TITLE_HEIGHT, x + 1, height), fill=WHITE)
        draw.line((x, TITLE_HEIGHT, x, height), fill=BLACK)
        draw.line((x + 2, TITLE_HEIGHT, x + 2, height), fill=BLACK)
    index = (today - start).days
    x0, y0, x1, y1 = cell_box(index)
    draw.rectangle((_inner_left(x0), y0 + 1, x1 - 1, y1 - 1), outline=RED, width=TODAY_FRAME)
    return image


def _inner_left(x0: int) -> int:
    """First pixel right of the column's left edge: the screen edge, or a double hairline."""
    return x0 + 1 if x0 == 0 else x0 + COLUMN_RULE


def _week_title(monday: date) -> str:
    sunday = monday + timedelta(days=6)
    if monday.month == sunday.month:
        return f"{monday.day}.–{sunday.day}. {MONTHS[sunday.month - 1]}"
    return f"{monday.day}. {MONTHS[monday.month - 1]} – {sunday.day}. {MONTHS[sunday.month - 1]}"


ALL_DAY, TIMED, MORE = "all_day", "timed", "more"


@dataclass(frozen=True)
class Line:
    color: str
    text: str
    kind: str
    time: str = ""


def _line(event, day: date) -> Line:
    if event.all_day:
        return Line(event.color, event.title, ALL_DAY)
    return Line(event.color, event.title, TIMED, f"{event.start:%H:%M}")


def events_top(box) -> int:
    return box[1] + DAY_HEADER + 3


def _week(image, draw, week, monday, today, events):
    days = [monday + timedelta(days=weekday) for weekday in range(7)]
    boxes = [cell_box(week * 7 + weekday) for weekday in range(7)]
    for box, day in zip(boxes, days):
        _day_header(image, draw, box, day, day == today)

    upcoming = [weekday for weekday, day in enumerate(days) if day >= today]
    spanning = [
        e for e in events if e.multi_day and e.first_day <= days[-1] and e.last_day >= max(days[0], today)
    ]
    bands = _lanes(spanning, days, upcoming[0] if upcoming else 7)
    room = (boxes[0][3] - events_top(boxes[0]) - 2) // STEP

    for event, lane, first, last in bands:
        if lane >= room:
            continue
        # A thin bar down the column's edge joins the event's chips from day to day.
        for weekday in range(first, last):
            x0 = boxes[weekday][0]
            top = events_top(boxes[weekday]) + lane * STEP
            bottom = events_top(boxes[weekday + 1]) + lane * STEP + STEP - 2
            draw.rectangle((x0 + JOIN_LEFT, top, x0 + JOIN_LEFT + 2, bottom), fill=PALETTE[event.color])
        for weekday in range(first, last + 1):
            x0, _, x1, _ = boxes[weekday]
            starts_here = days[weekday] == event.first_day
            label = event.title if event.all_day or not starts_here else f"{event.start:%H:%M} {event.title}"
            left = x0 + JOIN_LEFT if last > first else x0 + INSET
            top = events_top(boxes[weekday]) + lane * STEP
            _draw_line(draw, left, x1 - INSET, top, Line(event.color, label, ALL_DAY))

    for weekday, day in enumerate(days):
        if day < today:
            continue
        taken = {lane for _, lane, first, last in bands if first <= weekday <= last and lane < room}
        hidden_bands = sum(1 for _, lane, first, last in bands if first <= weekday <= last) - len(taken)
        free = [slot for slot in range(room) if slot not in taken]
        lines = [_line(e, day) for e in agenda(events, day) if not e.multi_day]
        if hidden_bands or len(lines) > len(free):
            shown = max(0, len(free) - 1)
            more = len(lines) - shown + hidden_bands
            lines = lines[:shown] + [Line("black", f"+{more} weitere", MORE)]
        x0, _, x1, _ = boxes[weekday]
        for slot, line in zip(free, lines):
            _draw_line(draw, x0 + INSET, x1 - INSET, events_top(boxes[weekday]) + slot * STEP, line)


def _lanes(events, days, first_upcoming):
    """Each multi-day event keeps one line through the week; returns (event, lane, first day, last day)."""
    placed = []
    spans = [
        (
            event,
            max(first_upcoming, (event.first_day - days[0]).days),
            min(6, (event.last_day - days[0]).days),
        )
        for event in events
    ]
    for event, first, last in sorted(spans, key=lambda span: (span[1], span[1] - span[2], span[0].title)):
        lane = 0
        while any(
            lane == other and o_first <= last and first <= o_last for _, other, o_first, o_last in placed
        ):
            lane += 1
        placed.append((event, lane, first, last))
    return placed


def _day_header(image, draw, box, day, is_today):
    x0, y0, x1, y1 = box
    if day.weekday() >= 5:
        # Every fourth pixel red: a light pink the panel can show.
        image.paste(_dither(x1 - x0, y1 - y0), (x0, y0))
    if day.weekday() > 0:
        # Days part with a broken rule, so the solid week columns stand out.
        for x in range(x0, x1 + 1):
            if (x - x0) % DAY_RULE[0] < DAY_RULE[1]:
                draw.point((x, y0), fill=BLACK)
    weekday = WEEKDAYS[day.weekday()]
    label = f"{weekday} {day.day}" if day.day != 1 else f"{weekday} 1. {MONTHS[day.month - 1]}"
    heading = _font(SIZE, bold=True)
    baseline = y0 + 1 + _centred(DAY_HEADER)
    if is_today:
        # The iPod's selection bar, in red.
        draw.rectangle((_inner_left(x0), y0 + 1, x1 - 1, y0 + DAY_HEADER), fill=RED)
        draw.text((x0 + INSET, baseline), label, font=heading, fill=WHITE, anchor="ls")
        draw.text((x1 - INSET, baseline), ">", font=heading, fill=WHITE, anchor="rs")
    else:
        if day.weekday() >= 5:
            draw.rectangle((x0 + INSET - 2, y0 + 2, x0 + INSET + heading.getlength(label) + 1, y0 + DAY_HEADER - 1),
                           fill=WHITE)  # fmt: skip
        draw.text((x0 + INSET, baseline), label, font=heading, fill=BLACK, anchor="ls")


@cache
def _dither(width: int, height: int) -> Image.Image:
    tile = Image.new("RGB", (width, height), WHITE)
    pixels = tile.load()
    for y in range(0, height, 2):
        for x in range(y // 2 % 2, width, 2):
            pixels[x, y] = RED
    return tile


def _draw_line(draw, x0, x1, top, line):
    font, bold = _font(SIZE), _font(SIZE, bold=True)
    baseline = top + _centred(STEP - 2)
    text_ink = BLACK if line.color in LIGHT else WHITE
    edge = BLACK if line.color in LIGHT else None
    bottom = top + STEP - 2
    if line.kind == ALL_DAY:
        draw.rounded_rectangle((x0, top, x1, bottom), RADIUS, fill=PALETTE[line.color], outline=edge)
        draw.text(
            (x0 + 4, baseline), _fit(line.text, bold, x1 - x0 - 7), font=bold, fill=text_ink, anchor="ls"
        )
    elif line.kind == TIMED:
        # Coloured text is too thin to show its ink on the panel, so the time carries the colour as a chip.
        chip_right = x0 + bold.getlength(line.time) + 6
        draw.rounded_rectangle((x0, top, chip_right, bottom), RADIUS, fill=PALETTE[line.color], outline=edge)
        draw.text((x0 + 3, baseline), line.time, font=bold, fill=text_ink, anchor="ls")
        title_left = chip_right + 4
        title = _fit(line.text, font, x1 - title_left)
        # White behind the title keeps it readable on the dithered weekend.
        draw.rectangle((chip_right + 1, top, title_left + font.getlength(title) + 2, bottom), fill=WHITE)
        draw.text((title_left, baseline), title, font=font, fill=BLACK, anchor="ls")
    else:
        draw.text((x0 + 1, baseline), _fit(line.text, font, x1 - x0 - 2), font=font, fill=BLACK, anchor="ls")


def _fit(text: str, font, width: float) -> str:
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"
