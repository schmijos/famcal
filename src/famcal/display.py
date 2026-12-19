import fcntl
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops

from famcal.render import HEIGHT, WIDTH

WAVESHARE_LIB = Path.home() / "famcal/vendor/e-Paper/RaspberryPi_JetsonNano/python/lib"
LOCK = Path.home() / "famcal/panel.lock"


def needs_refresh(image: Image.Image, state: Path) -> bool:
    """A refresh flickers for half a minute, so only do it when the picture differs from what the panel shows."""
    if not state.exists():
        return True
    with Image.open(state) as shown:
        if shown.size != image.size:
            return True
        return ImageChops.difference(shown.convert("RGB"), image.convert("RGB")).getbbox() is not None


def remember(image: Image.Image, state: Path) -> None:
    state.parent.mkdir(parents=True, exist_ok=True)
    partial = state.with_suffix(".partial.png")
    image.save(partial)
    partial.replace(state)


def show(image: Image.Image) -> None:
    assert image.size == (WIDTH, HEIGHT), f"panel needs {WIDTH}x{HEIGHT}, got {image.size}"
    sys.path.insert(0, os.environ.get("FAMCAL_WAVESHARE_LIB", str(WAVESHARE_LIB)))
    from waveshare_epd import epd7in3f

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "w") as lock:
        # The timer and bin/dev show must not drive the panel at the same time.
        fcntl.flock(lock, fcntl.LOCK_EX)
        epd = epd7in3f.EPD()
        epd.init()
        try:
            epd.display(epd.getbuffer(image))
        finally:
            epd.sleep()
