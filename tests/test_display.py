from PIL import Image

from famcal.display import needs_refresh, remember


def picture(colour):
    return Image.new("RGB", (800, 480), colour)


def test_first_run_refreshes_because_nothing_is_remembered(tmp_path):
    assert needs_refresh(picture("white"), tmp_path / "shown.png")


def test_same_picture_as_shown_leaves_the_panel_alone(tmp_path):
    remember(picture("white"), tmp_path / "shown.png")

    assert not needs_refresh(picture("white"), tmp_path / "shown.png")


def test_one_changed_pixel_refreshes(tmp_path):
    remember(picture("white"), tmp_path / "shown.png")
    changed = picture("white")
    changed.putpixel((400, 240), (255, 0, 0))

    assert needs_refresh(changed, tmp_path / "shown.png")


def test_remember_replaces_the_previous_picture(tmp_path):
    remember(picture("white"), tmp_path / "shown.png")
    remember(picture("red"), tmp_path / "shown.png")

    assert not needs_refresh(picture("red"), tmp_path / "shown.png")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["shown.png"]
