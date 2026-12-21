# famcal

Shows the family's Google calendars on a Waveshare 7.3" 7-colour e-paper (F, 800×480) driven by a Raspberry Pi Zero.
Landscape, seven days from today as columns with hours down the side, in the look of the first iPod
(Arial 11 px, title bar, thin rules, today as a red selection bar). Appointments are coloured blocks from start
to end, time and title on the first line, and share the width where they overlap. The hours shown are the
week's appointments, padded within 7–20 as far as an hour still holds three lines. All-day events are a green
bar across the top of a green frame; weekends are dithered light yellow, a double hairline parts the weeks.
Drawn upright and turned by `ROTATION` in render.py for the panel.

<img src="docs/panel.jpg" width="480" alt="The panel showing a week of the demo calendars, with its ribbon cable and driver board">

Calendars come from each Google calendar's *secret address in iCal format*, so no OAuth is involved.

## Components

| Part | Notes |
|---|---|
| [Raspberry Pi Zero 2 W](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/) ([product brief](https://pip.raspberrypi.com/documents/RP-008359-DS-raspberry-pi-zero-2-w-product-brief.pdf)) | needs the 40-pin header: the WH variant, or solder one on |
| [Waveshare 7.3inch e-Paper HAT (F)](https://www.waveshare.com/7.3inch-e-paper-hat-f.htm) ([manual](https://www.waveshare.com/wiki/7.3inch_e-Paper_HAT_(F)_Manual)) | ACeP, 7 inks, 800×480, ~35 s full refresh; panel, driver HAT and ribbon cable. Discontinued; the E6 successor [HAT (E)](https://www.waveshare.com/7.3inch-e-paper-hat-e.htm) needs another driver |
| microSD card | Raspberry Pi OS Lite (64-bit) |
| 5 V micro-USB power supply | 2.5 A per the product brief |
| any USB webcam | development loop only |

## Local

```sh
bin/setup                       # uv env, Arial from Microsoft's corefonts, .dev/pi_ed25519
bin/check                       # ruff + pytest
bin/run [--today 2026-12-16]    # tmp/famcal.png, demo calendars until config.toml exists
```

## Pi, calendar and camera loop

![Google Calendar feeds the Pi hourly; the Pi drives the panel; bin/dev pushes code and the USB camera looks at the panel](docs/overview.png)

`docs/overview.puml` is its source; render it with `plantuml -tpng docs/overview.puml`.

Once:

1. Put the Pi's `user@host` into `.dev/pi` (git-ignored; `FAMCAL_PI=user@host` overrides it).
   `bin/dev key` and append the line to `~/.ssh/authorized_keys` of that user on the Pi.
2. `bin/dev ping`, then `bin/dev setup` in a real terminal, since sudo on the Pi asks for the password
   (apt packages, SPI, Waveshare driver, venv). It reboots the Pi once to turn SPI on.

Then `bin/dev calibrate` once (and whenever the camera moves): it shows ArUco markers on the panel and stores
how to straighten the webcam picture in `.dev/rectify.json`.

`bin/dev install` puts a user timer on the Pi (linger on, so it runs from boot without a login): on the hour from 06:00 to 23:00 (the night stays quiet)
it renders and refreshes the panel only if the picture changed. `bin/dev status` shows its last run.

After that `bin/dev loop` pushes, renders on the Pi, refreshes the panel and prints the path of a straightened 800×480 camera picture.
`FAMCAL_CAMERA=/dev/videoN` picks another camera, `bin/dev cameras` lists them.

`bin/dev` reaches a LAN address and `/dev/video*`, which Claude's sandbox blocks, so it runs excluded:
`/sandbox exclude /path/to/famcal/bin/dev *`.
