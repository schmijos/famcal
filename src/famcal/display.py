import os
import sys
from pathlib import Path

from PIL import Image

from famcal.render import HEIGHT, WIDTH

WAVESHARE_LIB = Path.home() / "famcal/vendor/e-Paper/RaspberryPi_JetsonNano/python/lib"


def show(image: Image.Image) -> None:
    assert image.size == (WIDTH, HEIGHT), f"panel needs {WIDTH}x{HEIGHT}, got {image.size}"
    sys.path.insert(0, os.environ.get("FAMCAL_WAVESHARE_LIB", str(WAVESHARE_LIB)))
    from waveshare_epd import epd7in3f

    epd = epd7in3f.EPD()
    epd.init()
    try:
        epd.display(epd.getbuffer(image))
    finally:
        epd.sleep()
