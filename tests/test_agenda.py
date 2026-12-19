from datetime import date, datetime
from zoneinfo import ZoneInfo

from famcal.agenda import agenda, events_between

ZURICH = ZoneInfo("Europe/Zurich")


def calendar(*events: str) -> str:
    return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:test\r\n" + "".join(events) + "END:VCALENDAR\r\n"


def vevent(*lines: str) -> str:
    return (
        "BEGIN:VEVENT\r\nDTSTAMP:20261201T000000Z\r\n"
        + "".join(f"{line}\r\n" for line in lines)
        + "END:VEVENT\r\n"
    )


def test_weekly_event_occurs_every_week_in_range():
    ics = calendar(
        vevent(
            "UID:chor",
            "SUMMARY:Chor",
            "DTSTART;TZID=Europe/Zurich:20261201T193000",
            "DTEND;TZID=Europe/Zurich:20261201T213000",
            "RRULE:FREQ=WEEKLY;BYDAY=TU",
        )
    )

    events = events_between(ics, "red", date(2026, 12, 14), date(2026, 12, 27), ZURICH)

    assert [e.start for e in events] == [
        datetime(2026, 12, 15, 19, 30, tzinfo=ZURICH),
        datetime(2026, 12, 22, 19, 30, tzinfo=ZURICH),
    ]
    assert {(e.title, e.color) for e in events} == {("Chor", "red")}


def test_utc_event_is_shown_in_local_time():
    ics = calendar(
        vevent(
            "UID:velo",
            "SUMMARY:Velo",
            "DTSTART:20261216T170000Z",
            "DTEND:20261216T190000Z",
        )
    )

    [event] = events_between(ics, "green", date(2026, 12, 14), date(2026, 12, 20), ZURICH)

    assert event.start == datetime(2026, 12, 16, 18, 0, tzinfo=ZURICH)
    assert event.start.utcoffset() == ZURICH.utcoffset(datetime(2026, 12, 16))


def test_floating_time_is_taken_as_local():
    ics = calendar(
        vevent(
            "UID:f",
            "SUMMARY:Znacht",
            "DTSTART:20261217T180000",
            "DTEND:20261217T200000",
        )
    )

    [event] = events_between(ics, "blue", date(2026, 12, 14), date(2026, 12, 20), ZURICH)

    assert event.start == datetime(2026, 12, 17, 18, 0, tzinfo=ZURICH)


def test_multi_day_all_day_event_covers_each_day_but_not_its_end_date():
    ics = calendar(
        vevent(
            "UID:ski",
            "SUMMARY:Skiferien",
            "DTSTART;VALUE=DATE:20261226",
            "DTEND;VALUE=DATE:20261229",
        )
    )

    [event] = events_between(ics, "blue", date(2026, 12, 21), date(2027, 1, 3), ZURICH)

    assert event.all_day
    assert [d for d in range(24, 31) if event.on(date(2026, 12, d))] == [26, 27, 28]


def test_all_day_event_without_end_lasts_one_day():
    ics = calendar(vevent("UID:k", "SUMMARY:Kehricht", "DTSTART;VALUE=DATE:20261221"))

    [event] = events_between(ics, "black", date(2026, 12, 21), date(2026, 12, 27), ZURICH)

    assert event.on(date(2026, 12, 21))
    assert not event.on(date(2026, 12, 22))


def test_timed_event_over_midnight_appears_on_both_days():
    ics = calendar(
        vevent(
            "UID:silvester",
            "SUMMARY:Silvesterparty",
            "DTSTART;TZID=Europe/Zurich:20261231T200000",
            "DTEND;TZID=Europe/Zurich:20270101T020000",
        )
    )

    [event] = events_between(ics, "orange", date(2026, 12, 28), date(2027, 1, 3), ZURICH)

    assert event.on(date(2026, 12, 31))
    assert event.on(date(2027, 1, 1))
    assert not event.on(date(2027, 1, 2))


def test_cancelled_event_is_left_out():
    ics = calendar(
        vevent(
            "UID:a",
            "SUMMARY:Abgesagt",
            "STATUS:CANCELLED",
            "DTSTART:20261216T170000Z",
            "DTEND:20261216T180000Z",
        )
    )

    assert events_between(ics, "red", date(2026, 12, 14), date(2026, 12, 20), ZURICH) == []


def test_agenda_lists_all_day_events_first_then_by_start_time():
    ics = calendar(
        vevent(
            "UID:3",
            "SUMMARY:Abend",
            "DTSTART:20261216T190000Z",
            "DTEND:20261216T200000Z",
        ),
        vevent(
            "UID:1",
            "SUMMARY:Morgen",
            "DTSTART:20261216T070000Z",
            "DTEND:20261216T080000Z",
        ),
        vevent("UID:2", "SUMMARY:Geburtstag", "DTSTART;VALUE=DATE:20261216"),
        vevent(
            "UID:4",
            "SUMMARY:Anderer Tag",
            "DTSTART:20261217T070000Z",
            "DTEND:20261217T080000Z",
        ),
    )
    events = events_between(ics, "red", date(2026, 12, 14), date(2026, 12, 20), ZURICH)

    assert [e.title for e in agenda(events, date(2026, 12, 16))] == [
        "Geburtstag",
        "Morgen",
        "Abend",
    ]


def test_three_day_holiday_is_multi_day_from_first_to_last_night():
    ics = calendar(
        vevent("UID:ski", "SUMMARY:Skiferien", "DTSTART;VALUE=DATE:20261226", "DTEND;VALUE=DATE:20261229")
    )

    [event] = events_between(ics, "blue", date(2026, 12, 21), date(2027, 1, 3), ZURICH)

    assert event.multi_day
    assert (event.first_day, event.last_day) == (date(2026, 12, 26), date(2026, 12, 28))


def test_party_past_midnight_is_multi_day():
    ics = calendar(
        vevent(
            "UID:silvester",
            "SUMMARY:Silvesterparty",
            "DTSTART;TZID=Europe/Zurich:20261231T200000",
            "DTEND;TZID=Europe/Zurich:20270101T020000",
        )
    )

    [event] = events_between(ics, "orange", date(2026, 12, 28), date(2027, 1, 3), ZURICH)

    assert event.multi_day
    assert event.last_day == date(2027, 1, 1)


def test_evening_ending_exactly_at_midnight_stays_a_single_day():
    ics = calendar(
        vevent(
            "UID:abend",
            "SUMMARY:Konzert",
            "DTSTART;TZID=Europe/Zurich:20261216T200000",
            "DTEND;TZID=Europe/Zurich:20261217T000000",
        )
    )

    [event] = events_between(ics, "red", date(2026, 12, 14), date(2026, 12, 20), ZURICH)

    assert not event.multi_day


def test_single_all_day_event_is_not_multi_day():
    ics = calendar(
        vevent("UID:k", "SUMMARY:Kehricht", "DTSTART;VALUE=DATE:20261221", "DTEND;VALUE=DATE:20261222")
    )

    [event] = events_between(ics, "black", date(2026, 12, 21), date(2026, 12, 27), ZURICH)

    assert not event.multi_day
