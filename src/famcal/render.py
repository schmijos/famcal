from dataclasses import dataclass
from datetime import date, timedelta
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

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONTHS = [
    "Jan",
    "Feb",
    "Mär",
    "Apr",
    "Mai",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Okt",
    "Nov",
    "Dez",
]
WEEKS = 5

SIDEBAR_RIGHT = 156
GRID_LEFT, GRID_TOP, GRID_RIGHT, GRID_BOTTOM = 160, 18, WIDTH - 1, HEIGHT - 1
SECTIONS_TOP = 34
HEADER_HEIGHT = 18

FONTS = Path(__file__).resolve().parents[2] / "fonts"
BLACK, WHITE, RED = PALETTE["black"], PALETTE["white"], PALETTE["red"]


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


def section_boxes() -> list[tuple[int, int, int, int]]:
    height = (HEIGHT - SECTIONS_TOP) / 3
    return [
        (
            0,
            round(SECTIONS_TOP + i * height),
            SIDEBAR_RIGHT,
            round(SECTIONS_TOP + (i + 1) * height) - 3,
        )
        for i in range(3)
    ]


def render(title: str, today: date, events: list, todos: list[str]) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"

    draw.text(
        (SIDEBAR_RIGHT // 2, 16),
        title,
        font=_font(16, bold=True),
        fill=BLACK,
        anchor="mm",
    )
    tomorrow = today + timedelta(days=1)
    lists = [
        ("Heute", [_line(e, today) for e in agenda(events, today)]),
        ("Morgen", [_line(e, tomorrow) for e in agenda(events, tomorrow)]),
        ("Todos", [Line("black", todo, TODO) for todo in todos]),
    ]
    for (heading, lines), box in zip(lists, section_boxes()):
        _section(draw, box, heading, lines)

    start = first_day(today)
    for column, name in enumerate(WEEKDAYS):
        x0, _, _, _ = cell_box(column)
        draw.text((x0 + 3, GRID_TOP - 2), name, font=_font(13), fill=BLACK, anchor="ls")
    for index in range(7 * WEEKS):
        day = start + timedelta(days=index)
        _cell(draw, cell_box(index), day, day == today, agenda(events, day))

    assert image.size == (WIDTH, HEIGHT)
    return image


ALL_DAY, TIMED, TODO, MORE = "all_day", "timed", "todo", "more"
# Inks too light for white text on them (the panel's orange is dark enough, see the camera picture).
LIGHT = {"yellow"}


@dataclass(frozen=True)
class Line:
    color: str
    text: str
    kind: str
    time: str = ""


def _line(event, day: date) -> Line:
    if event.all_day:
        return Line(event.color, event.title, ALL_DAY)
    time = f"{event.start:%H:%M}" if event.start.date() == day else "…"
    return Line(event.color, event.title, TIMED, time)


def _section(draw, box, heading, lines):
    x0, y0, x1, y1 = box
    font = _font(13)
    draw.rectangle((x0, y0, x1, y0 + HEADER_HEIGHT), outline=BLACK)
    draw.text((x0 + 5, y0 + HEADER_HEIGHT - 4), heading, font=font, fill=BLACK, anchor="ls")
    underline_y = y0 + HEADER_HEIGHT - 2
    draw.line((x0 + 5, underline_y, x0 + 5 + font.getlength(heading), underline_y), fill=BLACK)
    body = (x0, y0 + HEADER_HEIGHT + 2, x1, y1)
    draw.rectangle(body, outline=BLACK)
    _lines(draw, (body[0] + 3, body[1] + 3, body[2] - 2, body[3] - 2), lines, 13)


def _cell(draw, box, day, is_today, events):
    x0, y0, x1, y1 = box
    draw.rectangle(box, outline=BLACK)
    label = str(day.day) if day.day != 1 else f"1. {MONTHS[day.month - 1]}"
    font = _font(13, bold=True)
    if is_today:
        draw.rectangle((x0 + 1, y0 + 1, x0 + 6 + font.getlength(label), y0 + 17), fill=RED)
    draw.text(
        (x0 + 4, y0 + 14),
        label,
        font=font,
        fill=WHITE if is_today else BLACK,
        anchor="ls",
    )
    _lines(draw, (x0 + 2, y0 + 19, x1 - 1, y1 - 1), [_line(e, day) for e in events], 11)


def _lines(draw, box, lines, size):
    x0, y0, x1, y1 = box
    step = size + 4
    room = max(0, (y1 - y0) // step)
    if len(lines) > room > 0:
        hidden = len(lines) - room + 1
        lines = lines[: room - 1] + [Line("black", f"+{hidden} weitere", MORE)]
    regular, bold = _font(size), _font(size, bold=True)
    for i, line in enumerate(lines[:room]):
        top = y0 + i * step
        baseline = top + size + 1
        if line.kind == ALL_DAY:
            ink = PALETTE[line.color]
            draw.rectangle((x0, top, x1, top + step - 2), fill=ink)
            text_ink = BLACK if line.color in LIGHT else WHITE
            draw.text(
                (x0 + 3, baseline), _fit(line.text, bold, x1 - x0 - 5), font=bold, fill=text_ink, anchor="ls"
            )
        elif line.kind == TIMED:
            # Coloured text is too thin to show its ink on the panel, so the time carries the colour as a chip.
            chip_right = x0 + bold.getlength(line.time) + 4
            draw.rectangle((x0, top, chip_right, top + step - 2), fill=PALETTE[line.color])
            text_ink = BLACK if line.color in LIGHT else WHITE
            draw.text((x0 + 2, baseline), line.time, font=bold, fill=text_ink, anchor="ls")
            title_left = chip_right + 3
            draw.text(
                (title_left, baseline),
                _fit(line.text, regular, x1 - title_left),
                font=regular,
                fill=BLACK,
                anchor="ls",
            )
        elif line.kind == TODO:
            draw.rectangle((x0 + 1, top + step // 2 - 2, x0 + 4, top + step // 2 + 1), fill=BLACK)
            draw.text(
                (x0 + 8, baseline),
                _fit(line.text, regular, x1 - x0 - 9),
                font=regular,
                fill=BLACK,
                anchor="ls",
            )
        else:
            draw.text(
                (x0 + 1, baseline),
                _fit(line.text, regular, x1 - x0 - 2),
                font=regular,
                fill=BLACK,
                anchor="ls",
            )


def _fit(text: str, font, width: float) -> str:
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"
