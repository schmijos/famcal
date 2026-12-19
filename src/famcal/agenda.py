from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo

import icalendar
import recurring_ical_events


@dataclass(frozen=True)
class Event:
    title: str
    start: date | datetime
    end: date | datetime
    color: str

    @property
    def all_day(self) -> bool:
        return not isinstance(self.start, datetime)

    @property
    def first_day(self) -> date:
        return self.start if self.all_day else self.start.date()

    @property
    def last_day(self) -> date:
        if self.end <= self.start:
            return self.first_day
        if self.all_day:
            return self.end - timedelta(days=1)
        return (self.end - timedelta(microseconds=1)).date()

    @property
    def multi_day(self) -> bool:
        return self.last_day > self.first_day

    def on(self, day: date) -> bool:
        if self.all_day:
            return self.start <= day < self.end
        tz = self.start.tzinfo
        day_start = datetime.combine(day, time(), tz)
        day_end = datetime.combine(day + timedelta(days=1), time(), tz)
        if self.start == self.end:
            return day_start <= self.start < day_end
        return self.start < day_end and self.end > day_start


def events_between(ics: str | bytes, color: str, first: date, last: date, tz: tzinfo) -> list[Event]:
    assert first <= last, f"empty range {first}..{last}"
    calendar = icalendar.Calendar.from_ical(ics)
    window_end = last + timedelta(days=1)
    events = []
    for component in recurring_ical_events.of(calendar).between(first, window_end):
        if str(component.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start = _local(component.decoded("DTSTART"), tz)
        events.append(
            Event(
                str(component.get("SUMMARY", "")),
                start,
                _end(component, start, tz),
                color,
            )
        )
    return events


def agenda(events: list[Event], day: date) -> list[Event]:
    def order(event: Event):
        if event.all_day:
            return (0, 0.0, event.title)
        return (1, event.start.timestamp(), event.title)

    return sorted((event for event in events if event.on(day)), key=order)


def _local(value: date | datetime, tz: tzinfo) -> date | datetime:
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is None:
        return value.replace(tzinfo=tz)
    return value.astimezone(tz)


def _end(component, start: date | datetime, tz: tzinfo) -> date | datetime:
    if "DTEND" in component:
        end = _local(component.decoded("DTEND"), tz)
        if isinstance(end, datetime) == isinstance(start, datetime):
            return end
    elif "DURATION" in component:
        return start + component.decoded("DURATION")
    if isinstance(start, datetime):
        return start
    return start + timedelta(days=1)
