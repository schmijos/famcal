from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from famcal.agenda import Event
from famcal.render import (
    HEADER_BOTTOM,
    PALETTE,
    TITLE_HEIGHT,
    _font,
    _rows,
    _wrap,
    layout,
    render,
    render_upright,
)

ZURICH = ZoneInfo("Europe/Zurich")
WEDNESDAY = date(2026, 12, 16)
THURSDAY = date(2026, 12, 17)


def colours_in(image, box):
    return {colour for _, colour in image.crop(box).getcolors(maxcolors=1 << 16)}


def at(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZURICH)


def timed(title, day, start, end, colour):
    return Event(title, at(day, *start), at(day, *end), colour)


def all_day(title, first, last, colour):
    return Event(title, first, last + timedelta(days=1), colour)


def middle_of_column(plan, column):
    left, right = plan.content(column)
    return (left + right) // 2


def column_body(plan, column):
    left, right = plan.content(column)
    return (left, plan.time_top + 1, right + 1, plan.time_bottom)


def test_picture_fills_the_landscape_panel():
    assert render_upright(WEDNESDAY, []).size == (800, 480)
    assert render(WEDNESDAY, []).size == (800, 480)


def test_only_the_panel_inks_are_used_so_nothing_gets_dithered_by_the_driver():
    events = [
        timed("Zahnarzt mit sehr langem Titel", WEDNESDAY, (9 + n, 0), (10 + n, 30), colour)
        for n, colour in enumerate(c for c in PALETTE if c != "white")
    ] + [all_day("Ferien", THURSDAY, THURSDAY, "green")]

    image = render_upright(WEDNESDAY, events)

    assert colours_in(image, (0, 0, 800, 480)) <= set(PALETTE.values())


def test_the_week_starts_today_and_runs_seven_days():
    a_week_later = WEDNESDAY + timedelta(days=7)
    events = [timed("Zu spät", a_week_later, (10, 0), (11, 0), "blue")]

    plan = layout(WEDNESDAY, events)
    image = render_upright(WEDNESDAY, events)

    assert plan.days[0] == WEDNESDAY and plan.days[-1] == date(2026, 12, 22)
    assert PALETTE["blue"] not in colours_in(image, (0, 0, 800, 480))


def test_today_is_framed_by_a_double_hairline_from_the_top_to_the_bottom_edge():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    black, white = PALETTE["black"], PALETTE["white"]
    x, y = middle_of_column(plan, 0), plan.y(12.5)
    assert [image.getpixel((x, row)) for row in (0, 1, 2)] == [black, white, black]
    assert [image.getpixel((x, row)) for row in (479, 478, 477)] == [black, white, black]
    assert [image.getpixel((plan.x(0) + dx, y)) for dx in range(3)] == [black, white, black]
    assert [image.getpixel((plan.x(1) - dx, y)) for dx in range(3)] == [black, white, black]


def test_no_red_is_left_on_a_plain_week():
    assert PALETTE["red"] not in colours_in(render_upright(WEDNESDAY, []), (0, 0, 800, 480))


def ink_box(image, box):
    crop = image.crop(box)
    return crop.point(lambda v: 255 if v == 0 else 0).convert("L").getbbox()


def test_today_heading_shows_the_date_big_over_the_title_and_the_heading_row():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    left, right = plan.content(0)
    _, top, _, bottom = ink_box(image, (left, 4, right + 1, HEADER_BOTTOM))
    assert bottom - top >= 20


def test_month_title_is_centred_over_the_days_after_today():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    left = plan.x(1) + 1
    ink = ink_box(image, (left, 0, 800, TITLE_HEIGHT - 5))
    assert abs(ink[0] - (800 - left - ink[2])) <= 2


def test_all_day_line_running_on_from_today_breaks_at_the_frame():
    holidays = all_day("Skiferien", WEDNESDAY, date(2026, 12, 18), "green")

    plan = layout(WEDNESDAY, [holidays])
    image = render_upright(WEDNESDAY, [holidays])

    y = plan.lane_top(0) + 5
    assert [image.getpixel((plan.x(1) - dx, y)) for dx in range(3)] == [
        PALETTE["black"],
        PALETTE["white"],
        PALETTE["black"],
    ]
    assert image.getpixel((plan.inner(1)[0] + 1, y)) == PALETTE["green"]


def test_monday_right_after_today_gets_no_extra_hairline_beside_the_frame():
    sunday = date(2026, 12, 20)
    plan = layout(sunday, [])
    image = render_upright(sunday, [])

    assert image.getpixel((plan.x(1) + 2, plan.y(12.5))) == PALETTE["white"]


def test_weekend_days_are_dithered_light_yellow_and_weekdays_stay_white():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    saturday, sunday, monday = 3, 4, 5
    for weekend in (saturday, sunday):
        x = middle_of_column(plan, weekend)
        patch = image.crop((x - 10, plan.y(8.2), x + 10, plan.y(8.8)))
        yellow = {colour: count for count, colour in patch.getcolors()}.get(PALETTE["yellow"], 0)
        assert 0.15 < yellow / (patch.width * patch.height) < 0.35
    x = middle_of_column(plan, monday)
    assert PALETTE["yellow"] not in colours_in(image, (x - 10, plan.y(8.2), x + 10, plan.y(8.8)))


def test_appointment_spans_from_its_start_to_its_end():
    swimming = timed("Schwimmen", THURSDAY, (16, 0), (17, 30), "blue")

    plan = layout(WEDNESDAY, [swimming])
    image = render_upright(WEDNESDAY, [swimming])

    x = plan.content(1)[1] - 3
    assert image.getpixel((x, plan.y(16) + 1)) == PALETTE["blue"]
    assert image.getpixel((x, plan.y(17.5) - 2)) == PALETTE["blue"]
    assert image.getpixel((x, plan.y(16) - 2)) != PALETTE["blue"]
    assert image.getpixel((x, plan.y(17.5) + 2)) != PALETTE["blue"]


def test_blue_appointment_carries_white_text():
    swimming = timed("Schwimmen", THURSDAY, (16, 0), (17, 30), "blue")

    plan = layout(WEDNESDAY, [swimming])
    image = render_upright(WEDNESDAY, [swimming])

    x0, y0, x1, y1 = plan.block_box(plan.blocks[0])
    assert colours_in(image, (x0 + 2, y0 + 2, x1 - 1, y1 - 1)) == {PALETTE["blue"], PALETTE["white"]}


def test_yellow_appointment_gets_black_text_and_a_black_edge():
    party = timed("Geburtstagsfest", THURSDAY, (14, 0), (16, 0), "yellow")

    plan = layout(WEDNESDAY, [party])
    image = render_upright(WEDNESDAY, [party])

    x0, y0, x1, y1 = plan.block_box(plan.blocks[0])
    assert image.getpixel(((x0 + x1) // 2, y0)) == PALETTE["black"]
    assert colours_in(image, (x0 + 2, y0 + 2, x1 - 1, y1 - 1)) == {PALETTE["yellow"], PALETTE["black"]}


def test_overlapping_appointments_share_the_day_side_by_side():
    dentist = timed("Zahnarzt", THURSDAY, (9, 0), (11, 0), "blue")
    call = timed("Telefon", THURSDAY, (10, 0), (12, 0), "green")

    plan = layout(WEDNESDAY, [dentist, call])
    image = render_upright(WEDNESDAY, [dentist, call])

    left, right = plan.content(1)
    assert image.getpixel((left + 2, plan.y(10.5))) == PALETTE["blue"]
    assert image.getpixel((right - 2, plan.y(10.5))) == PALETTE["green"]
    assert image.getpixel((right - 2, plan.y(9.5))) != PALETTE["green"]


def test_back_to_back_appointments_each_keep_the_full_width():
    first = timed("Zahnarzt", THURSDAY, (9, 0), (10, 0), "blue")
    second = timed("Telefon", THURSDAY, (10, 0), (11, 0), "green")

    plan = layout(WEDNESDAY, [first, second])
    image = render_upright(WEDNESDAY, [first, second])

    left, right = plan.content(1)
    assert image.getpixel((right - 2, plan.y(9.5))) == PALETTE["blue"]
    assert image.getpixel((left + 2, plan.y(10.5))) == PALETTE["green"]


def test_an_hour_is_tall_enough_for_three_lines_when_the_appointments_allow():
    retro = timed("Retro", THURSDAY, (14, 0), (15, 0), "green")

    plan = layout(WEDNESDAY, [retro])

    assert _rows(plan.block_box(plan.blocks[0])) == 3
    assert 7 <= plan.first_hour <= 14 and 15 <= plan.last_hour <= 20


def test_hours_shown_cover_the_appointments_of_the_week():
    breakfast = timed("Zmorge", THURSDAY, (7, 0), (8, 0), "green")
    dinner = timed("Znacht", THURSDAY, (17, 0), (18, 0), "green")

    plan = layout(WEDNESDAY, [breakfast, dinner])

    assert (plan.first_hour, plan.last_hour) == (7, 18)


def test_hours_widen_for_an_early_or_a_late_appointment():
    early = layout(WEDNESDAY, [timed("Flug", THURSDAY, (5, 30), (6, 30), "green")])
    late = layout(WEDNESDAY, [timed("Konzert", THURSDAY, (21, 0), (23, 30), "green")])

    assert early.first_hour == 5
    assert late.last_hour == 24


def test_title_starts_beside_the_time():
    swimming = timed("Schwimmen", THURSDAY, (16, 0), (17, 30), "blue")

    plan = layout(WEDNESDAY, [swimming])
    image = render_upright(WEDNESDAY, [swimming])

    x0, y0, x1, _ = plan.block_box(plan.blocks[0])
    beside_the_time = (x0 + 2 + round(_font(11, bold=True).getlength("16:00 ")), y0 + 2, x1 - 1, y0 + 11)
    assert PALETTE["white"] in colours_in(image, beside_the_time)


def test_appointment_past_midnight_continues_the_next_morning():
    party = Event("Silvester", at(WEDNESDAY, 22), at(THURSDAY, 1), "orange")

    plan = layout(WEDNESDAY, [party])
    image = render_upright(WEDNESDAY, [party])

    assert PALETTE["orange"] in colours_in(image, column_body(plan, 0))
    assert PALETTE["orange"] in colours_in(image, column_body(plan, 1))
    assert plan.first_hour == 0


def tint_ratio(image, plan, column, colour):
    x = middle_of_column(plan, column)
    patch = image.crop((x - 10, plan.y(12.2), x + 10, plan.y(12.8)))
    return {c: n for n, c in patch.getcolors()}.get(PALETTE[colour], 0) / (patch.width * patch.height)


def test_all_day_event_is_a_green_line_on_top_and_tints_its_day_light_green_whatever_its_calendar():
    rubbish = all_day("Kehricht", THURSDAY, THURSDAY, "blue")

    plan = layout(WEDNESDAY, [rubbish])
    image = render_upright(WEDNESDAY, [rubbish])

    left, right = plan.inner(1)
    top = plan.lane_top(0)
    assert colours_in(image, (left + 3, top + 2, right - 3, top + 10)) == {PALETTE["green"], PALETTE["white"]}
    assert 0.08 < tint_ratio(image, plan, 1, "green") < 0.18
    assert PALETTE["green"] not in colours_in(image, (left, TITLE_HEIGHT + 1, right + 1, HEADER_BOTTOM))
    assert tint_ratio(image, plan, 2, "green") == 0
    assert PALETTE["blue"] not in colours_in(image, (0, 0, 800, 480))


def test_all_day_line_is_square_with_a_black_edge_and_spans_its_day_from_side_to_side():
    rubbish = all_day("Kehricht", THURSDAY, THURSDAY, "green")

    plan = layout(WEDNESDAY, [rubbish])
    image = render_upright(WEDNESDAY, [rubbish])

    left, right = plan.inner(1)
    top = plan.lane_top(0)
    assert image.getpixel((left, top)) == PALETTE["black"]
    assert image.getpixel((left + 1, top + 1)) == PALETTE["green"]
    assert image.getpixel((right - 1, top + 1)) == PALETTE["green"]


def test_multi_day_event_tints_all_its_days_and_a_weekend_day_turns_green():
    holidays = all_day("Skiferien", THURSDAY, date(2026, 12, 19), "blue")

    plan = layout(WEDNESDAY, [holidays])
    image = render_upright(WEDNESDAY, [holidays])

    wednesday, thursday, friday, saturday, sunday = 0, 1, 2, 3, 4
    for day in (thursday, friday, saturday):
        assert 0.08 < tint_ratio(image, plan, day, "green") < 0.18
    assert tint_ratio(image, plan, saturday, "yellow") == 0
    assert tint_ratio(image, plan, wednesday, "green") == 0
    assert tint_ratio(image, plan, sunday, "green") == 0


def test_two_all_day_events_on_one_day_stack_their_lines():
    rubbish = all_day("Kehricht", THURSDAY, THURSDAY, "green")
    birthday = all_day("Geburtstag Lea", THURSDAY, THURSDAY, "orange")

    plan = layout(WEDNESDAY, [rubbish, birthday])
    image = render_upright(WEDNESDAY, [rubbish, birthday])

    left = plan.inner(1)[0]
    assert plan.lanes == 2
    assert image.getpixel((left + 1, plan.lane_top(0) + 1)) == PALETTE["green"]
    assert image.getpixel((left + 1, plan.lane_top(1) + 1)) == PALETTE["green"]


def test_day_headings_are_centred_in_their_columns():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    left, right = plan.content(1)
    header = image.crop((left, TITLE_HEIGHT + 1, right + 1, HEADER_BOTTOM))
    ink = header.point(lambda v: 255 if v == 0 else 0).convert("L").getbbox()
    assert abs(ink[0] - (header.width - ink[2])) <= 2


def test_appointment_lasting_a_day_or_longer_is_shown_like_an_all_day_event():
    conference = Event("Konferenz", at(THURSDAY, 9), at(date(2026, 12, 18), 17), "blue")

    plan = layout(WEDNESDAY, [conference])

    assert [band.label for band in plan.bands] == ["09:00 Konferenz"]
    assert plan.blocks == ()


def test_a_week_with_monday_in_it_parts_the_weeks_with_a_double_hairline():
    plan = layout(WEDNESDAY, [])
    image = render_upright(WEDNESDAY, [])

    monday = 5
    x, y = plan.x(monday), plan.y(12.5)
    assert [image.getpixel((x + dx, y)) for dx in range(3)] == [
        PALETTE["black"],
        PALETTE["white"],
        PALETTE["black"],
    ]


def test_titles_wrap_at_spaces_and_end_in_an_ellipsis_when_they_run_out_of_lines():
    font = _font(11)

    assert _wrap("Velotour mit Ruedi", font, 50, 3) == ["Velotour", "mit Ruedi"]
    assert _wrap("Velotour mit Ruedi und Anna", font, 60, 2)[-1].endswith("…")
    assert _wrap("Bibliotheksrückgabe", font, 60, 2)[0].endswith("…")


def test_first_line_leaves_room_for_the_time_and_moves_a_long_first_word_below_it():
    font = _font(11)

    assert _wrap("Velotour mit Ruedi", font, 80, 3, indent=30) == ["Velotour", "mit Ruedi"]
    assert _wrap("Bibliotheksrückgabe", font, 110, 2, indent=30) == ["", "Bibliotheksrückgabe"]
    assert _wrap("Bibliotheksrückgabe", font, 110, 1, indent=30)[0].endswith("…")
