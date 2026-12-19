from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from famcal.agenda import agenda

WIDTH, HEIGHT = 800, 480
# The panel hangs in portrait; the picture is drawn upright and turned for the landscape controller.
PORTRAIT = (HEIGHT, WIDTH)
ROTATION = -90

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
WEEKS = 2

GRID_TOP = 26
LABEL_WIDTH = 40
JOIN_LEFT = 31
INSET = 4
TODAY_FRAME = 4
SIZE, STEP = 12, 16
# Light chips get a black edge so they hold on a light background.
LIGHT = {"yellow"}

FONTS = Path(__file__).resolve().parents[2] / "fonts"


@cache
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf")), size)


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

    start = first_day(today)
    for week in range(WEEKS):
        monday = start + timedelta(days=7 * week)
        x0, _, x1, _ = cell_box(week * 7)
        draw.text(
            ((x0 + x1) // 2, GRID_TOP - 7),
            _week_title(monday),
            font=_font(14, bold=True),
            fill=BLACK,
            anchor="ms",
        )
        _week(image, draw, week, monday, today, events)

    return image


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


def _week(image, draw, week, monday, today, events):
    days = [monday + timedelta(days=weekday) for weekday in range(7)]
    boxes = [cell_box(week * 7 + weekday) for weekday in range(7)]
    for box, day in zip(boxes, days):
        _cell_frame(image, draw, box, day)

    upcoming = [weekday for weekday, day in enumerate(days) if day >= today]
    spanning = [
        e for e in events if e.multi_day and e.first_day <= days[-1] and e.last_day >= max(days[0], today)
    ]
    bands = _lanes(spanning, days, upcoming[0] if upcoming else 7)
    room = (boxes[0][3] - boxes[0][1] - 2 * INSET) // STEP

    for event, lane, first, last in bands:
        if lane >= room:
            continue
        # Chips of one event reach left into a strip where a bar joins them from day to day.
        joined = last > first
        for weekday in range(first, last):
            x0, y0, _, _ = boxes[weekday]
            below = boxes[weekday + 1][1] + INSET + lane * STEP
            left = x0 + JOIN_LEFT
            draw.rectangle(
                (left, y0 + INSET + lane * STEP, left + 4, below + STEP - 2), fill=PALETTE[event.color]
            )
        for weekday in range(first, last + 1):
            x0, y0, x1, _ = boxes[weekday]
            starts_here = days[weekday] == event.first_day
            label = event.title if event.all_day or not starts_here else f"{event.start:%H:%M} {event.title}"
            left = x0 + (JOIN_LEFT if joined else LABEL_WIDTH)
            _draw_line(draw, left, x1 - INSET, y0 + INSET + lane * STEP, Line(event.color, label, ALL_DAY))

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
        x0, y0, x1, _ = boxes[weekday]
        for slot, line in zip(free, lines):
            _draw_line(draw, x0 + LABEL_WIDTH, x1 - INSET, y0 + INSET + slot * STEP, line)

    for box, day in zip(boxes, days):
        if day == today:
            x0, y0, x1, y1 = box
            draw.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), outline=RED, width=TODAY_FRAME)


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


def _cell_frame(image, draw, box, day):
    x0, y0, x1, y1 = box
    if day.weekday() >= 5:
        # Every fourth pixel red: a light pink the panel can show, instead of loud yellow.
        image.paste(_dither(x1 - x0, y1 - y0), (x0, y0))
    draw.rectangle(box, outline=BLACK)
    left = x0 + INSET + 1
    draw.text(
        (left, y0 + INSET + 14), WEEKDAYS[day.weekday()], font=_font(15, bold=True), fill=BLACK, anchor="ls"
    )
    label = str(day.day) if day.day != 1 else f"1.{MONTHS[day.month - 1]}"
    draw.text((left, y0 + INSET + 32), label, font=_font(15 if day.day != 1 else 10), fill=BLACK, anchor="ls")


@cache
def _dither(width: int, height: int) -> Image.Image:
    tile = Image.new("RGB", (width, height), WHITE)
    pixels = tile.load()
    for y in range(0, height, 2):
        for x in range(y // 2 % 2, width, 2):
            pixels[x, y] = RED
    return tile


def _draw_line(draw, x0, x1, top, line):
    regular, bold = _font(SIZE), _font(SIZE, bold=True)
    baseline = top + SIZE + (STEP - SIZE) // 2 - 1
    text_ink = BLACK if line.color in LIGHT else WHITE
    edge = BLACK if line.color in LIGHT else None
    if line.kind == ALL_DAY:
        draw.rectangle((x0, top, x1, top + STEP - 2), fill=PALETTE[line.color], outline=edge)
        draw.text(
            (x0 + 3, baseline), _fit(line.text, bold, x1 - x0 - 5), font=bold, fill=text_ink, anchor="ls"
        )
    elif line.kind == TIMED:
        # Coloured text is too thin to show its ink on the panel, so the time carries the colour as a chip.
        chip_right = x0 + bold.getlength(line.time) + 4
        draw.rectangle((x0, top, chip_right, top + STEP - 2), fill=PALETTE[line.color], outline=edge)
        draw.text((x0 + 2, baseline), line.time, font=bold, fill=text_ink, anchor="ls")
        title_left = chip_right + 3
        title = _fit(line.text, regular, x1 - title_left)
        # White behind the title keeps it readable on the dithered weekend.
        draw.rectangle(
            (chip_right + 1, top, title_left + regular.getlength(title) + 2, top + STEP - 2), fill=WHITE
        )
        draw.text((title_left, baseline), title, font=regular, fill=BLACK, anchor="ls")
    else:
        draw.text(
            (x0 + 1, baseline), _fit(line.text, regular, x1 - x0 - 2), font=regular, fill=BLACK, anchor="ls"
        )


def _fit(text: str, font, width: float) -> str:
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"
