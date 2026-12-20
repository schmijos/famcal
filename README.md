# famcal

Shows the family's Google calendars on a Waveshare 7.3" 7-colour e-paper (F, 800×480) driven by a Raspberry Pi Zero.
Landscape, seven days from today as columns with hours down the side, in the look of the first iPod
(Arial 11 px, title bar, thin rules, today as a red selection bar). Appointments are coloured blocks from start
to end, time and title on the first line, and share the width where they overlap. The hours shown are the
week's appointments, padded within 7–20 as far as an hour still holds three lines. All-day events are a yellow
bar across the top of a yellow frame; weekends are dithered light green, a double hairline parts the weeks. Drawn upright and turned by `ROTATION` in render.py for the panel.

<img src="docs/panel.jpg" width="320" alt="The panel in its packaging foam, showing the demo calendars, with the Raspberry Pi Zero 2 W beside it">

Calendars come from each Google calendar's *secret address in iCal format*, so no OAuth is involved.

## Local

```sh
bin/setup                       # uv env, Arial from Microsoft's corefonts, .dev/pi_ed25519
bin/check                       # ruff + pytest
bin/run [--today 2026-12-16]    # tmp/famcal.png, demo calendars until config.toml exists
```

## Pi and camera loop

```plantuml
@startuml
skinparam monochrome false
rectangle "Dell\nbin/dev" as dev #LightBlue
rectangle "Pi Zero\n~/famcal/app" as pi #PaleGreen
rectangle "e-paper 7.3\" (F)" as paper #Gold
rectangle "laptop camera" as cam #Pink
dev --> pi : push (rsync) / show (ssh)
pi --> paper : SPI, ~30 s refresh
cam --> paper : looks at
cam --> dev : look → tmp/look/latest.jpg
@enduml
```

Once:

1. `bin/dev key` and append the line to `~/.ssh/authorized_keys` of `pizero@192.168.1.83`
   (other address: `FAMCAL_PI=user@host`).
2. `bin/dev ping`, then `bin/dev setup` in a real terminal, since sudo on the Pi asks for the password
   (apt packages, SPI, Waveshare driver, venv). It reboots the Pi once to turn SPI on.

Then `bin/dev calibrate` once (and whenever the camera moves): it shows ArUco markers on the panel and stores
how to straighten the webcam picture in `.dev/rectify.json`.

`bin/dev install` puts a user timer on the Pi (linger on, so it runs from boot without a login): on the hour from 06:00 to 23:00 (the night stays quiet)
it renders and refreshes the panel only if the picture changed. `bin/dev status` shows its last run.

After that `bin/dev loop` pushes, renders on the Pi, refreshes the panel and prints the path of a straightened 800×480 camera picture.
`FAMCAL_CAMERA=/dev/videoN` picks another camera, `bin/dev cameras` lists them.

`bin/dev` reaches a LAN address and `/dev/video*`, which Claude's sandbox blocks, so it runs excluded:
`/sandbox exclude /home/josua/Work/famcal/bin/dev *`.
