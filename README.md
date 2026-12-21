# famcal

Shows the family's Google calendars on a Waveshare 7.3" 7-colour e-paper (F, 800×480) driven by a Raspberry Pi Zero.
Landscape, seven days from today as columns with hours down the side, in the look of the first iPod
(Arial 11 px, title bar, thin rules, today framed by a double hairline with its date big). Appointments are coloured blocks from start
to end, time and title on the first line, and share the width where they overlap. The hours shown are the
week's appointments, padded within 7–20 as far as an hour still holds three lines. All-day events are a green
bar on top and tint their day light green; weekends are dithered light yellow, a double hairline parts the weeks.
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

## Setup

This gets the calendar onto your panel. You can try it without any hardware first:

```sh
bin/setup    # Python env via uv, Arial from Microsoft's corefonts, an SSH key for the Pi
bin/run      # renders tmp/famcal.png
```

Without a `config.toml` you get the demo calendars. `bin/run --today 2026-12-16` shows the week from the photo.

To see your own calendars, copy `config.example.toml` to `config.toml` and add one entry per calendar. The URL is
the calendar's secret address in iCal format (Google Calendar → Settings → the calendar → Integrate calendar).
Treat it like a password: anyone who has it can read the calendar. That's why `config.toml` is git-ignored.

For the panel:

1. Flash Raspberry Pi OS Lite (64-bit) onto the microSD card. Enable SSH and Wi-Fi in the Raspberry Pi Imager.
2. Put the HAT onto the Pi and connect the panel with the ribbon cable.
3. Write the Pi's `user@host` into `.dev/pi`.
4. Run `bin/dev key` and append its output to `~/.ssh/authorized_keys` on the Pi.
5. Run `bin/dev ping`. It should print the OS and SPI.
6. Run `bin/dev setup` in a real terminal. sudo on the Pi asks for your password. It installs the packages, the
   Waveshare driver and a venv, turns SPI on and reboots the Pi if it has to.
7. Run `bin/dev show`. After about 30 seconds your week is on the panel.
8. Run `bin/dev install`. A timer on the Pi now checks the calendars every hour from 06:00 to 23:00 and once after
   boot. The panel only refreshes if the picture changed. `bin/dev status` shows the last run.

## Development setup

This is only for changing the code. It needs the setup above, a working panel and a USB webcam pointed at the
panel. That way I see the real colours without walking over to it.

![Google Calendar feeds the Pi hourly; the Pi drives the panel; bin/dev pushes code and the USB camera looks at the panel](docs/overview.png)

1. Run `bin/check` for ruff and the tests.
2. Run `bin/run` and look at `tmp/famcal.png`. It's quicker than the panel.
3. Run `bin/dev calibrate`. It shows ArUco markers on the panel and learns how to straighten the camera picture.
   Run it again whenever the camera or the panel moves.
4. Run `bin/dev loop`. It pushes the code, renders on the Pi, refreshes the panel and prints the path of a
   straightened 800×480 photo of it.

`bin/dev cameras` lists the cameras and `FAMCAL_CAMERA=/dev/videoN` picks another one.

`bin/dev` needs the LAN and `/dev/video*`. Claude Code's sandbox blocks both, so I excluded it:
`/sandbox exclude /path/to/famcal/bin/dev *`.

The diagram's source is `docs/overview.puml` (`plantuml -tpng docs/overview.puml`).

## License

MIT, see [LICENSE](LICENSE). Arial and the Waveshare driver aren't part of the repository and keep their own
licenses.
