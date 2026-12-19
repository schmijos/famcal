from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from famcal.agenda import agenda

WIDTH, HEIGHT = 800, 480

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
BLACK, WHITE, RED, YELLOW = PALETTE["black"], PALETTE["white"], PALETTE["red"], PALETTE["yellow"]

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
WEEKS = 3

GRID_LEFT, GRID_TOP, GRID_RIGHT, GRID_BOTTOM = 0, 22, WIDTH - 1, HEIGHT - 1
CONTENT_TOP = 26
INSET = 5
TODAY_FRAME = 4
# Font size and line step in a week, tried in order until every day of it fits.
SIZES = [(15, 20), (14, 18), (13, 16), (12, 15), (11, 13)]
# Inks too light for white text on them (the panel's orange is dark enough, see the camera picture).
LIGHT = {"yellow"}

FONTS = Path(__file__).resolve().parents[2] / "fonts"


@cache
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf")), size)


def first_day(today: date) -> date:
    return today - timedelta(days=today.weekday())


def cell_box(index: int) -> tuple[int, int, int, int]:
    assert 0 <= index < 7 * WEEKS, f"cell {index} outside the grid"
    row, column = divmod(index, 7)
    return (
        GRID_LEFT + round(column * (GRID_RIGHT - GRID_LEFT) / 7),
        GRID_TOP + round(row * (GRID_BOTTOM - GRID_TOP) / WEEKS),
        GRID_LEFT + round((column + 1) * (GRID_RIGHT - GRID_LEFT) / 7),
        GRID_TOP + round((row + 1) * (GRID_BOTTOM - GRID_TOP) / WEEKS),
    )


def render(today: date, events: list) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"

    for column, name in enumerate(WEEKDAYS):
        x0, _, x1, _ = cell_box(column)
        draw.text(((x0 + x1) // 2, GRID_TOP - 4), name, font=_font(16, bold=True), fill=BLACK, anchor="ms")
    start = first_day(today)
    for row in range(WEEKS):
        _week(draw, row, start + timedelta(days=7 * row), today, events)

    assert image.size == (WIDTH, HEIGHT)
    return image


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


def _week(draw, row, monday, today, events):
    days = [monday + timedelta(days=column) for column in range(7)]
    boxes = [cell_box(row * 7 + column) for column in range(7)]
    for box, day in zip(boxes, days):
        _cell_frame(draw, box, day)

    upcoming = [column for column, day in enumerate(days) if day >= today]
    spanning = [
        e for e in events if e.multi_day and e.first_day <= days[-1] and e.last_day >= max(days[0], today)
    ]
    bands = _lanes(spanning, days, upcoming[0] if upcoming else 7)
    singles = [[e for e in agenda(events, day) if not e.multi_day] if day >= today else [] for day in days]
    cell_height = boxes[0][3] - boxes[0][1]

    for size, step in SIZES:
        room = (cell_height - CONTENT_TOP - INSET) // step
        if all(_fits(bands, column, singles[column], room) for column in range(7)):
            overflow = False
            break
    else:
        overflow = True

    visible = [band for band in bands if band[1] < (room - 1 if overflow else room)]
    for event, lane, first, last in visible:
        top = boxes[first][1] + CONTENT_TOP + lane * step
        x0, x1 = boxes[first][0] + INSET, boxes[last][2] - INSET
        starts_here = days[first] == event.first_day
        label = event.title if event.all_day or not starts_here else f"{event.start:%H:%M} {event.title}"
        _draw_line(draw, x0, x1, top, Line(event.color, label, ALL_DAY), size, step)

    for column, day in enumerate(days):
        taken = {lane for _, lane, first, last in visible if first <= column <= last}
        hidden_bands = sum(1 for _, lane, first, last in bands if first <= column <= last) - len(taken)
        free = [slot for slot in range(room) if slot not in taken]
        lines = [_line(e, day) for e in singles[column]]
        if hidden_bands or len(lines) > len(free):
            shown = max(0, len(free) - 1)
            more = len(lines) - shown + hidden_bands
            lines = lines[:shown] + [Line("black", f"+{more} weitere", MORE)]
        x0, y0, x1, _ = boxes[column]
        for slot, line in zip(free, lines):
            _draw_line(draw, x0 + INSET, x1 - INSET, y0 + CONTENT_TOP + slot * step, line, size, step)

    for box, day in zip(boxes, days):
        if day == today:
            x0, y0, x1, y1 = box
            draw.rectangle((x0 + 1, y0 + 1, x1 - 1, y1 - 1), outline=RED, width=TODAY_FRAME)


def _lanes(events, days, first_upcoming):
    """Each multi-day event keeps one line through the week; returns (event, lane, first column, last column)."""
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


def _fits(bands, column, singles, room) -> bool:
    taken = {lane for _, lane, first, last in bands if first <= column <= last}
    if any(lane >= room for lane in taken):
        return False
    return len(singles) <= room - len(taken)


def _cell_frame(draw, box, day):
    x0, y0, _, _ = box
    weekend = day.weekday() >= 5
    draw.rectangle(box, fill=YELLOW if weekend else WHITE, outline=BLACK)
    label = str(day.day) if day.day != 1 else f"1. {MONTHS[day.month - 1]}"
    draw.text((x0 + INSET + 1, y0 + 20), label, font=_font(17, bold=True), fill=BLACK, anchor="ls")


def _draw_line(draw, x0, x1, top, line, size, step):
    regular, bold = _font(size), _font(size, bold=True)
    baseline = top + size + (step - size) // 2 - 1
    text_ink = BLACK if line.color in LIGHT else WHITE
    # A yellow chip would vanish on the yellow weekend, so light chips get a black edge.
    edge = BLACK if line.color in LIGHT else None
    if line.kind == ALL_DAY:
        draw.rectangle((x0, top, x1, top + step - 2), fill=PALETTE[line.color], outline=edge)
        draw.text(
            (x0 + 3, baseline), _fit(line.text, bold, x1 - x0 - 5), font=bold, fill=text_ink, anchor="ls"
        )
    elif line.kind == TIMED:
        # Coloured text is too thin to show its ink on the panel, so the time carries the colour as a chip.
        chip_right = x0 + bold.getlength(line.time) + 4
        draw.rectangle((x0, top, chip_right, top + step - 2), fill=PALETTE[line.color], outline=edge)
        draw.text((x0 + 2, baseline), line.time, font=bold, fill=text_ink, anchor="ls")
        title_left = chip_right + 3
        draw.text(
            (title_left, baseline),
            _fit(line.text, regular, x1 - title_left),
            font=regular,
            fill=BLACK,
            anchor="ls",
        )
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
