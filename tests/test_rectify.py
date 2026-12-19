import cv2
import numpy as np
import pytest
from rectify import HEIGHT, WIDTH, calibrate, pattern, sheet, warp

CAMERA = (1280, 720)


def photograph(panel: np.ndarray, corners, mirrored: bool) -> np.ndarray:
    """A grey room with the panel seen at an angle, like the webcam on the desk."""
    panel_bgr = cv2.cvtColor(panel, cv2.COLOR_GRAY2BGR)
    homography = cv2.getPerspectiveTransform(
        np.float32([(0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)]), np.float32(corners)
    )
    photo = cv2.warpPerspective(panel_bgr, homography, CAMERA, borderValue=(90, 90, 90))
    return cv2.flip(photo, 1) if mirrored else photo


SKEWED = [(330, 170), (980, 200), (960, 600), (310, 560)]


@pytest.mark.parametrize("mirrored", [False, True])
def test_skewed_photo_comes_back_straight(mirrored):
    calibration = calibrate(photograph(pattern(), SKEWED, mirrored))

    straight = cv2.cvtColor(warp(photograph(pattern(), SKEWED, mirrored), calibration), cv2.COLOR_BGR2GRAY)

    assert calibration["mirrored"] == mirrored
    assert calibration["markers"] == [0, 1, 2, 3, 4, 5]
    assert np.mean(cv2.absdiff(straight, pattern())) < 12


def test_photo_without_markers_is_refused():
    blank = np.full((HEIGHT, WIDTH), 255, np.uint8)

    with pytest.raises(ValueError, match="found 0 of 6 markers"):
        calibrate(photograph(blank, SKEWED, mirrored=False))


def test_photo_from_another_resolution_asks_for_recalibration():
    calibration = calibrate(photograph(pattern(), SKEWED, mirrored=False))

    with pytest.raises(ValueError, match="recalibrate"):
        warp(np.zeros((1080, 1920, 3), np.uint8), calibration)


def test_contact_sheet_lays_frames_out_six_per_row():
    calibration = calibrate(photograph(pattern(), SKEWED, mirrored=False))
    frames = [photograph(pattern(), SKEWED, mirrored=False)] * 7

    grid = sheet(frames, calibration)

    tile_w, tile_h = WIDTH // 3, HEIGHT // 3
    assert grid.shape == (2 * (tile_h + 4), 6 * (tile_w + 4), 3)
