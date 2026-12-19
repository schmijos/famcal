from datetime import date, datetime
from zoneinfo import ZoneInfo

from famcal.agenda import Event
from famcal.render import CONTENT_TOP, INSET, PALETTE, SIZES, cell_box, render

ZURICH = ZoneInfo("Europe/Zurich")
WEDNESDAY = date(2026, 12, 16)
MONDAY = date(2026, 12, 14)


def colours_in(image, box):
    return {colour for _, colour in image.crop(box).getcolors(maxcolors=1 << 16)}


def timed(title, day, hour, colour):
    return Event(
        title,
        datetime(day.year, day.month, day.day, hour, tzinfo=ZURICH),
        datetime(day.year, day.month, day.day, hour + 1, tzinfo=ZURICH),
        colour,
    )


def content(index):
    """A cell without its frame, date and the today marker."""
    x0, y0, x1, y1 = cell_box(index)
    return (x0 + INSET + 1, y0 + CONTENT_TOP, x1 - INSET - 1, y1 - INSET - 1)


def line(index, slot):
    x0, y0, x1, _ = cell_box(index)
    _, step = SIZES[0]
    top = y0 + CONTENT_TOP + slot * step
    return (x0 + INSET + 1, top + 2, x1 - INSET - 1, top + step - 4)


def test_image_fits_the_panel():
    image = render(WEDNESDAY, [])

    assert image.size == (800, 480)


def test_only_the_panel_inks_are_used_so_nothing_gets_dithered():
    events = [
        timed("Zahnarzt mit sehr langem Titel", WEDNESDAY, 9, colour)
        for colour in PALETTE
        if colour != "white"
    ]

    image = render(WEDNESDAY, events)

    assert colours_in(image, (0, 0, 800, 480)) <= set(PALETTE.values())


def test_three_weeks_from_monday_and_today_has_a_red_frame():
    image = render(WEDNESDAY, [])

    x0, y0, x1, y1 = cell_box(2)
    assert image.getpixel((x0 + 2, (y0 + y1) // 2)) == PALETTE["red"]
    assert image.getpixel((x1 - 2, (y0 + y1) // 2)) == PALETTE["red"]
    assert PALETTE["red"] not in colours_in(image, cell_box(1))
    assert PALETTE["red"] not in colours_in(image, cell_box(9))
    assert cell_box(20)[3] == 479


def test_weekend_cells_are_yellow_and_weekdays_white():
    image = render(WEDNESDAY, [])

    saturday, sunday, friday = cell_box(5), cell_box(13), cell_box(4)
    assert image.getpixel((saturday[0] + 50, saturday[1] + 80)) == PALETTE["yellow"]
    assert image.getpixel((sunday[0] + 50, sunday[1] + 80)) == PALETTE["yellow"]
    assert image.getpixel((friday[0] + 50, friday[1] + 80)) == PALETTE["white"]


def test_past_days_keep_their_date_but_not_their_events():
    events = [timed("Zahnarzt", MONDAY, 9, "green"), timed("Chor", WEDNESDAY, 19, "orange")]

    image = render(WEDNESDAY, events)

    assert PALETTE["green"] not in colours_in(image, cell_box(0))
    assert PALETTE["orange"] in colours_in(image, content(2))


def test_event_colour_shows_up_in_its_days_cell_only():
    christmas = Event("Weihnachten", date(2026, 12, 25), date(2026, 12, 26), "green")

    image = render(WEDNESDAY, [christmas])

    assert PALETTE["green"] in colours_in(image, cell_box(7 + 4))
    assert PALETTE["green"] not in colours_in(image, cell_box(7 + 3))
    assert PALETTE["green"] not in colours_in(image, cell_box(7 + 5))


def test_blue_chip_carries_white_text():
    holiday = Event("Skiferien", date(2026, 12, 17), date(2026, 12, 18), "blue")

    image = render(WEDNESDAY, [holiday])

    assert colours_in(image, line(3, 0)) == {PALETTE["blue"], PALETTE["white"]}


def test_yellow_chip_on_the_yellow_weekend_gets_black_text_and_a_black_edge():
    birthday = Event("Geburtstag Lea", date(2026, 12, 19), date(2026, 12, 20), "yellow")

    image = render(WEDNESDAY, [birthday])

    x0, y0, x1, _ = line(5, 0)
    edge = (x0 - 1, y0 - 2, x1 + 1, y0 - 1)
    assert colours_in(image, line(5, 0)) <= {PALETTE["yellow"], PALETTE["black"]}
    assert PALETTE["black"] in colours_in(image, edge)


def test_busy_day_shows_all_seven_events():
    events = [timed(f"Termin {hour}", WEDNESDAY, hour, "blue") for hour in range(8, 14)]
    events.append(timed("Letzter", WEDNESDAY, 18, "orange"))

    image = render(WEDNESDAY, events)

    assert PALETTE["orange"] in colours_in(image, content(2))


def test_multi_day_event_is_one_band_across_the_grid_lines():
    holiday = Event("Skiferien", date(2026, 12, 17), date(2026, 12, 20), "blue")

    image = render(WEDNESDAY, [holiday])

    _, y0, _, y1 = line(3, 0)
    band_y = (y0 + y1) // 2
    assert image.getpixel((cell_box(4)[0], band_y)) == PALETTE["blue"]
    assert image.getpixel((cell_box(5)[0], band_y)) == PALETTE["blue"]
    assert PALETTE["blue"] not in colours_in(image, cell_box(6))


def test_band_that_began_in_the_past_starts_today():
    holiday = Event("Skiferien", date(2026, 12, 14), date(2026, 12, 19), "blue")

    image = render(WEDNESDAY, [holiday])

    assert PALETTE["blue"] not in colours_in(image, cell_box(1))
    assert PALETTE["blue"] in colours_in(image, content(2))
    assert PALETTE["blue"] in colours_in(image, content(4))


def test_band_keeps_its_line_so_single_events_go_below_it():
    holiday = Event("Skiferien", date(2026, 12, 17), date(2026, 12, 19), "blue")
    swimming = timed("Schwimmen", date(2026, 12, 18), 16, "orange")

    image = render(WEDNESDAY, [holiday, swimming])

    assert PALETTE["blue"] in colours_in(image, line(4, 0))
    assert PALETTE["orange"] in colours_in(image, line(4, 1))


def test_event_past_midnight_is_a_band_into_the_next_day():
    party = Event(
        "Silvesterparty",
        datetime(2026, 12, 17, 20, tzinfo=ZURICH),
        datetime(2026, 12, 18, 2, tzinfo=ZURICH),
        "red",
    )

    image = render(WEDNESDAY, [party])

    assert PALETTE["red"] in colours_in(image, content(3))
    assert PALETTE["red"] in colours_in(image, content(4))
    assert PALETTE["red"] not in colours_in(image, content(5))
