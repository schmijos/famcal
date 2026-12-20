from datetime import date, datetime
from zoneinfo import ZoneInfo

from famcal.agenda import Event
from famcal.render import INSET, JOIN_LEFT, PALETTE, STEP, cell_box, events_top, render, render_portrait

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
    """Where a day's events go: below its heading, inside the today frame."""
    x0, _, x1, y1 = cell_box(index)
    return (x0 + INSET, events_top(cell_box(index)), x1 - INSET, y1 - 3)


def line(index, slot):
    x0, _, x1, _ = cell_box(index)
    top = events_top(cell_box(index)) + slot * STEP
    return (x0 + INSET + 3, top + 3, x1 - INSET - 3, top + STEP - 5)


def test_portrait_picture_is_turned_to_fit_the_landscape_panel():
    assert render_portrait(WEDNESDAY, []).size == (480, 800)
    assert render(WEDNESDAY, []).size == (800, 480)


def test_only_the_panel_inks_are_used_so_nothing_gets_dithered_by_the_driver():
    events = [
        timed("Zahnarzt mit sehr langem Titel", WEDNESDAY, 9, colour)
        for colour in PALETTE
        if colour != "white"
    ]

    image = render_portrait(WEDNESDAY, events)

    assert colours_in(image, (0, 0, 480, 800)) <= set(PALETTE.values())


def test_three_weeks_side_by_side_and_today_has_a_red_frame():
    image = render_portrait(WEDNESDAY, [])

    x0, y0, x1, y1 = cell_box(2)
    assert cell_box(0)[0] == 0 and 150 < cell_box(7)[0] < 170 and 310 < cell_box(14)[0] < 330
    assert cell_box(13)[3] == 799
    assert image.getpixel((x0 + 2, (y0 + y1) // 2)) == PALETTE["red"]
    assert image.getpixel((x1 - 2, (y0 + y1) // 2)) == PALETTE["red"]
    assert PALETTE["red"] not in colours_in(image, cell_box(1))
    assert PALETTE["red"] not in colours_in(image, cell_box(9))


def test_weeks_are_parted_by_a_double_hairline_even_on_the_weekend_and_beside_today():
    next_wednesday = date(2026, 12, 23)
    image = render_portrait(next_wednesday, [])

    for week in (1, 2):
        x = cell_box(week * 7)[0]
        for weekday in (2, 5):
            _, y0, _, y1 = cell_box(week * 7 + weekday)
            middle = (y0 + y1) // 2
            assert [image.getpixel((x + dx, middle)) for dx in range(3)] == [
                PALETTE["black"],
                PALETTE["white"],
                PALETTE["black"],
            ]


def test_days_part_with_a_dashed_rule_lighter_than_the_week_lines():
    image = render_portrait(WEDNESDAY, [])

    x0, y0, x1, _ = cell_box(8)
    rule = [image.getpixel((x, y0)) for x in range(x0 + 4, x1 - 4)]
    black = rule.count(PALETTE["black"])
    assert 0.5 < black / len(rule) < 0.7
    assert PALETTE["white"] in rule


def test_weekend_is_dithered_light_red_and_weekdays_stay_white():
    image = render_portrait(WEDNESDAY, [])

    x0, y0, _, _ = cell_box(12)
    patch = image.crop((x0 + 60, y0 + 40, x0 + 100, y0 + 80))
    counts = {colour: n for n, colour in patch.getcolors()}
    assert counts[PALETTE["red"]] == counts[PALETTE["white"]] // 3
    assert PALETTE["red"] not in colours_in(image, content(11))


def test_past_days_keep_their_date_but_not_their_events():
    events = [timed("Zahnarzt", MONDAY, 9, "green"), timed("Chor", WEDNESDAY, 19, "orange")]

    image = render_portrait(WEDNESDAY, events)

    assert PALETTE["green"] not in colours_in(image, cell_box(0))
    assert PALETTE["orange"] in colours_in(image, content(2))


def test_event_colour_shows_up_in_its_days_cell_only():
    christmas = Event("Weihnachten", date(2026, 12, 25), date(2026, 12, 26), "green")

    image = render_portrait(WEDNESDAY, [christmas])

    assert PALETTE["green"] in colours_in(image, cell_box(7 + 4))
    assert PALETTE["green"] not in colours_in(image, cell_box(7 + 3))
    assert PALETTE["green"] not in colours_in(image, content(7 + 5))


def test_blue_chip_carries_white_text():
    dentist = Event("Zahnarzt", date(2026, 12, 17), date(2026, 12, 18), "blue")

    image = render_portrait(WEDNESDAY, [dentist])

    assert colours_in(image, line(3, 0)) == {PALETTE["blue"], PALETTE["white"]}


def test_yellow_chip_gets_black_text_and_a_black_edge():
    birthday = Event("Geburtstag Lea", date(2026, 12, 19), date(2026, 12, 20), "yellow")

    image = render_portrait(WEDNESDAY, [birthday])

    x0, y0, x1, _ = line(5, 0)
    chip_top = y0 - 3
    edge = (x0, chip_top, x1, chip_top + 1)
    assert colours_in(image, line(5, 0)) <= {PALETTE["yellow"], PALETTE["black"]}
    assert PALETTE["black"] in colours_in(image, edge)


def test_a_day_holds_six_events_in_twelve_pixel_type():
    events = [timed(f"Termin {hour}", WEDNESDAY, hour, "blue") for hour in range(8, 13)]
    events.append(timed("Letzter", WEDNESDAY, 18, "orange"))

    image = render_portrait(WEDNESDAY, events)

    assert PALETTE["orange"] in colours_in(image, content(2))


def test_a_seventh_event_makes_room_for_a_more_line():
    events = [timed(f"Termin {hour}", WEDNESDAY, hour, "blue") for hour in range(8, 14)]
    events.append(timed("Letzter", WEDNESDAY, 18, "orange"))

    image = render_portrait(WEDNESDAY, events)

    assert PALETTE["orange"] not in colours_in(image, content(2))


def test_multi_day_event_is_joined_from_day_to_day():
    holiday = Event("Skiferien", date(2026, 12, 17), date(2026, 12, 20), "blue")

    image = render_portrait(WEDNESDAY, [holiday])

    x0, _, _, _ = cell_box(4)
    border_between_friday_and_saturday = cell_box(5)[1]
    assert image.getpixel((x0 + JOIN_LEFT + 2, border_between_friday_and_saturday)) == PALETTE["blue"]
    assert PALETTE["blue"] in colours_in(image, line(5, 0))
    assert PALETTE["blue"] not in colours_in(image, cell_box(6))


def test_band_that_began_in_the_past_starts_today():
    holiday = Event("Skiferien", date(2026, 12, 14), date(2026, 12, 19), "blue")

    image = render_portrait(WEDNESDAY, [holiday])

    assert PALETTE["blue"] not in colours_in(image, cell_box(1))
    assert PALETTE["blue"] in colours_in(image, content(2))
    assert PALETTE["blue"] in colours_in(image, content(4))


def test_band_keeps_its_line_so_single_events_go_below_it():
    holiday = Event("Skiferien", date(2026, 12, 17), date(2026, 12, 19), "blue")
    swimming = timed("Schwimmen", date(2026, 12, 18), 16, "orange")

    image = render_portrait(WEDNESDAY, [holiday, swimming])

    assert PALETTE["blue"] in colours_in(image, line(4, 0))
    assert PALETTE["orange"] in colours_in(image, line(4, 1))


def test_event_past_midnight_continues_on_the_next_day():
    party = Event(
        "Silvesterparty",
        datetime(2026, 12, 17, 20, tzinfo=ZURICH),
        datetime(2026, 12, 18, 2, tzinfo=ZURICH),
        "orange",
    )

    image = render_portrait(WEDNESDAY, [party])

    assert PALETTE["orange"] in colours_in(image, content(3))
    assert PALETTE["orange"] in colours_in(image, content(4))
    assert PALETTE["orange"] not in colours_in(image, content(5))


def test_titles_on_the_dithered_weekend_sit_on_white():
    swimming = timed("Schwimmen", date(2026, 12, 19), 10, "blue")

    image = render_portrait(WEDNESDAY, [swimming])

    x0, y0, _, y1 = line(5, 0)
    title_area = (x0 + 45, y0, x0 + 90, y1)
    assert PALETTE["red"] not in colours_in(image, title_area)
