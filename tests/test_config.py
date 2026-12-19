import pytest

from famcal.config import load


def test_relative_calendar_path_is_resolved_against_the_config_file(tmp_path):
    (tmp_path / "config.toml").write_text(
        '[[calendars]]\nname = "Familie"\nurl = "cal/familie.ics"\ncolor = "blue"\n'
    )

    config = load(tmp_path / "config.toml")

    assert config.calendars[0].source == str(tmp_path / "cal/familie.ics")
    assert config.title == "Kalender"
    assert config.todos == []


def test_google_url_is_kept_as_is(tmp_path):
    url = "https://calendar.google.com/calendar/ical/x/private-y/basic.ics"
    (tmp_path / "config.toml").write_text(f'[[calendars]]\nname = "Familie"\nurl = "{url}"\ncolor = "red"\n')

    assert load(tmp_path / "config.toml").calendars[0].source == url


def test_white_is_refused_because_it_is_the_paper(tmp_path):
    (tmp_path / "config.toml").write_text('[[calendars]]\nname = "Papa"\nurl = "a.ics"\ncolor = "white"\n')

    with pytest.raises(ValueError, match="calendar 'Papa': colour 'white'"):
        load(tmp_path / "config.toml")


def test_config_without_calendars_is_refused(tmp_path):
    (tmp_path / "config.toml").write_text('title = "Leer"\n')

    with pytest.raises(ValueError, match="no \\[\\[calendars\\]\\]"):
        load(tmp_path / "config.toml")
