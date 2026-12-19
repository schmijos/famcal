import argparse
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image

from famcal import config as configuration
from famcal.agenda import events_between
from famcal.render import WEEKS, first_day, render


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="famcal")
    parser.add_argument("--config", type=Path, default=configuration.default_path())
    parser.add_argument("--out", type=Path, help="write the image as PNG")
    parser.add_argument("--display", action="store_true", help="show the image on the e-paper")
    parser.add_argument("--today", type=date.fromisoformat, help="pretend it is this day (YYYY-MM-DD)")
    parser.add_argument("--image", type=Path, help="show this 800x480 picture instead of the calendar")
    parser.add_argument("--state", type=Path, help="with --display: remember what the panel shows here")
    parser.add_argument(
        "--only-changed", action="store_true", help="with --state: skip the refresh if nothing changed"
    )
    args = parser.parse_args(argv)
    if not (args.out or args.display):
        parser.error("nothing to do: give --out and/or --display")
    if args.only_changed and not args.state:
        parser.error("--only-changed needs --state")

    image = Image.open(args.image).convert("RGB") if args.image else calendar_image(args)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        image.save(args.out)
        print(args.out)
    if args.display:
        from famcal.display import needs_refresh, remember, show

        if args.only_changed and not needs_refresh(image, args.state):
            print("unchanged, panel left alone")
            return
        show(image)
        if args.state:
            remember(image, args.state)
        print("panel refreshed")


def calendar_image(args) -> Image.Image:
    config = configuration.load(args.config)
    today = args.today or datetime.now(config.tz).date()
    first = first_day(today)
    last = first + timedelta(days=7 * WEEKS - 1)
    events = [
        event
        for calendar in config.calendars
        for event in events_between(calendar.read(), calendar.color, first, last, config.tz)
    ]
    return render(today, events)


if __name__ == "__main__":
    main()
