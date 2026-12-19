"""Experiment: does the panel honour a partial window (0x83) and refresh only inside it?

Window layout as in GxEPD2's GDEY073D46 driver: x, inclusive x end, y, exclusive y end ("controller issue"), 0x01.
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(
    0,
    os.environ.get(
        "FAMCAL_WAVESHARE_LIB", str(Path.home() / "famcal/vendor/e-Paper/RaspberryPi_JetsonNano/python/lib")
    ),
)
from waveshare_epd import epd7in3f

INK = {"black": 0, "white": 1, "green": 2, "blue": 3, "red": 4, "yellow": 5, "orange": 6}
INK_RGB = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "red": (255, 0, 0),
    "yellow": (255, 255, 0),
    "orange": (255, 128, 0),
}


def window(epd, x, y, w, h, scan):
    xe, ye = x + w - 1, y + h
    epd.send_command(0x83)
    for value in (x >> 8, x & 255, xe >> 8, xe & 255, y >> 8, y & 255, ye >> 8, ye & 255, scan):
        epd.send_data(value)


def refresh(epd, border):
    epd.send_command(0x04)
    epd.ReadBusyH()
    epd.send_command(0x50)
    epd.send_data(border)
    epd.send_command(0x12)
    epd.send_data(0x00)
    epd.ReadBusyH()
    epd.send_command(0x02)
    epd.send_data(0x00)
    epd.ReadBusyH()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=["window", "full-data"])
    parser.add_argument("--box", type=int, nargs=4, default=[320, 200, 160, 80], metavar=("X", "Y", "W", "H"))
    parser.add_argument("--ink", choices=INK, default="red")
    parser.add_argument(
        "--scan",
        type=lambda v: int(v, 0),
        default=0x01,
        help="last 0x83 byte; UC8179's PT_SCAN: 1 all gates, 0 window only",
    )
    parser.add_argument("--border", type=lambda v: int(v, 0), default=0x3F)
    parser.add_argument(
        "--base", default=str(Path.home() / "famcal/last.png"), help="full-data: what the rest shows"
    )
    args = parser.parse_args()
    x, y, w, h = args.box
    assert x % 2 == 0 and w % 2 == 0, "two pixels per byte"
    pair = INK[args.ink] << 4 | INK[args.ink]

    epd = epd7in3f.EPD()
    epd.init()
    started = time.monotonic()
    if args.variant == "window":
        window(epd, x, y, w, h, args.scan)
        epd.send_command(0x10)
        epd.send_data2([pair] * (w * h // 2))
    else:
        from PIL import Image, ImageDraw

        base = Image.open(args.base).convert("RGB")
        ImageDraw.Draw(base).rectangle((x, y, x + w - 1, y + h - 1), fill=INK_RGB[args.ink])
        epd.send_command(0x10)
        epd.send_data2(epd.getbuffer(base))
        window(epd, x, y, w, h, args.scan)
    sent = time.monotonic()
    refresh(epd, args.border)
    done = time.monotonic()
    print(
        f"{args.variant} box={args.box} ink={args.ink} scan={args.scan}: data {sent - started:.1f} s, refresh {done - sent:.1f} s"
    )
    epd.sleep()


if __name__ == "__main__":
    main()
