from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from famcal.agenda import Event
from famcal.render import PALETTE, cell_box, render, section_boxes

ZURICH = ZoneInfo("Europe/Zurich")
WEDNESDAY = date(2026, 12, 16)


def colours_in(image, box):
    return {colour for _, colour in image.crop(box).getcolors(maxcolors=1 << 16)}


def test_image_fits_the_panel():
    image = render("Schmid Kalender", WEDNESDAY, [])

    assert image.size == (800, 480)


def test_only_the_panel_inks_are_used_so_nothing_gets_dithered():
    events = [
        Event(
            "Zahnarzt mit sehr langem Titel",
            datetime(2026, 12, 16, 9, tzinfo=ZURICH),
            datetime(2026, 12, 16, 10, tzinfo=ZURICH),
            colour,
        )
        for colour in PALETTE
        if colour != "white"
    ]

    image = render("Schmid Kalender", WEDNESDAY, events)

    assert colours_in(image, (0, 0, 800, 480)) <= set(PALETTE.values())


def test_grid_starts_on_monday_of_the_current_week_and_marks_today_in_red():
    image = render("Schmid Kalender", WEDNESDAY, [])

    assert PALETTE["red"] in colours_in(image, cell_box(2))
    assert PALETTE["red"] not in colours_in(image, cell_box(1))
    assert PALETTE["red"] not in colours_in(image, cell_box(9))


def test_event_colour_shows_up_in_its_days_cell_only():
    friday_next_week = date(2026, 12, 25)
    event = Event("Weihnachten", friday_next_week, date(2026, 12, 26), "green")

    image = render("Schmid Kalender", WEDNESDAY, [event])

    assert PALETTE["green"] in colours_in(image, cell_box(7 + 4))
    assert PALETTE["green"] not in colours_in(image, cell_box(7 + 3))
    assert PALETTE["green"] not in colours_in(image, cell_box(7 + 5))


def test_todays_event_also_appears_in_the_heute_box():
    event = Event(
        "Chor",
        datetime(2026, 12, 16, 19, 30, tzinfo=ZURICH),
        datetime(2026, 12, 16, 21, tzinfo=ZURICH),
        "orange",
    )

    image = render("Schmid Kalender", WEDNESDAY, [event])

    heute = (0, 54, 156, 180)
    morgen = (0, 202, 156, 328)
    assert PALETTE["orange"] in colours_in(image, heute)
    assert PALETTE["orange"] not in colours_in(image, morgen)


def test_yellow_chip_carries_black_text_because_white_on_yellow_is_unreadable():
    event = Event("Geburtstag Lea", WEDNESDAY, date(2026, 12, 17), "yellow")

    image = render("Schmid Kalender", WEDNESDAY, [event])

    x0, y0, x1, _ = cell_box(2)
    first_line = (x0 + 3, y0 + 20, x1 - 2, y0 + 32)
    assert colours_in(image, first_line) == {PALETTE["yellow"], PALETTE["black"]}


def test_blue_chip_carries_white_text():
    event = Event("Skiferien", WEDNESDAY, date(2026, 12, 17), "blue")

    image = render("Schmid Kalender", WEDNESDAY, [event])

    x0, y0, x1, _ = cell_box(2)
    first_line = (x0 + 3, y0 + 20, x1 - 2, y0 + 32)
    assert colours_in(image, first_line) == {PALETTE["blue"], PALETTE["white"]}


def test_event_past_midnight_keeps_its_colour_on_the_next_day():
    event = Event(
        "Silvesterparty",
        datetime(2026, 12, 16, 20, tzinfo=ZURICH),
        datetime(2026, 12, 17, 2, tzinfo=ZURICH),
        "red",
    )

    image = render("Schmid Kalender", WEDNESDAY, [event])

    assert PALETTE["red"] in colours_in(image, cell_box(3))
    assert PALETTE["red"] not in colours_in(image, cell_box(4))


def test_event_the_day_after_tomorrow_appears_in_the_uebermorgen_box_only():
    friday = date(2026, 12, 18)
    event = Event(
        "Turnen",
        datetime(2026, 12, 18, 17, tzinfo=ZURICH),
        datetime(2026, 12, 18, 18, tzinfo=ZURICH),
        "green",
    )

    image = render("Schmid Kalender", WEDNESDAY, [event])

    heute, morgen, uebermorgen = section_boxes()
    assert friday == WEDNESDAY + timedelta(days=2)
    assert PALETTE["green"] in colours_in(image, uebermorgen)
    assert PALETTE["green"] not in colours_in(image, heute)
    assert PALETTE["green"] not in colours_in(image, morgen)
