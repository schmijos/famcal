"""Turns a camera photo of the panel into a straight 800x480 view.

Calibrate once with ArUco markers shown on the panel; afterwards every photo is warped with the stored homography.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 800, 480
MARKER = 140
QUIET = 20
POSITIONS = [
    (x, y)
    for y in (QUIET, HEIGHT - QUIET - MARKER)
    for x in (QUIET, (WIDTH - MARKER) // 2, WIDTH - QUIET - MARKER)
]
DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def pattern() -> np.ndarray:
    image = np.full((HEIGHT, WIDTH), 255, np.uint8)
    for marker_id, (x, y) in enumerate(POSITIONS):
        image[y : y + MARKER, x : x + MARKER] = cv2.aruco.generateImageMarker(DICTIONARY, marker_id, MARKER)
    return image


def marker_corners(marker_id: int) -> list[tuple[int, int]]:
    x, y = POSITIONS[marker_id]
    return [(x, y), (x + MARKER, y), (x + MARKER, y + MARKER), (x, y + MARKER)]


def calibrate(photo: np.ndarray) -> dict:
    gray = cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    detector = cv2.aruco.ArucoDetector(DICTIONARY, cv2.aruco.DetectorParameters())
    # Webcams often mirror, and a mirrored marker reads as no marker at all.
    for mirrored in (False, True):
        corners, ids, _ = detector.detectMarkers(cv2.flip(gray, 1) if mirrored else gray)
        found = [] if ids is None else [(c, i) for c, i in zip(corners, ids.flatten()) if i < len(POSITIONS)]
        if len(found) >= 4:
            break
    else:
        raise ValueError(f"found {len(found)} of {len(POSITIONS)} markers, need 4")

    seen = np.float32([point for c, _ in found for point in c.reshape(4, 2)])
    wanted = np.float32([point for _, i in found for point in marker_corners(i)])
    homography, _ = cv2.findHomography(seen, wanted, cv2.RANSAC, 3.0)
    error = float(
        np.mean(np.linalg.norm(cv2.perspectiveTransform(seen[None], homography)[0] - wanted, axis=1))
    )
    if mirrored:
        homography = homography @ np.array([[-1, 0, width - 1], [0, 1, 0], [0, 0, 1]], float)
    return {
        "homography": homography.tolist(),
        "camera_size": [width, height],
        "mirrored": mirrored,
        "markers": sorted(int(i) for _, i in found),
        "error_px": round(error, 2),
    }


def warp(photo: np.ndarray, calibration: dict) -> np.ndarray:
    height, width = photo.shape[:2]
    if [width, height] != calibration["camera_size"]:
        raise ValueError(
            f"photo is {width}x{height}, calibration was {calibration['camera_size']}: recalibrate"
        )
    return cv2.warpPerspective(photo, np.array(calibration["homography"]), (WIDTH, HEIGHT))


def sheet(frames: list[np.ndarray], calibration: dict, columns: int = 6, scale: float = 1 / 3) -> np.ndarray:
    """Straightened frames in a grid, numbered from 0, to see a refresh unfold."""
    assert frames, "no frames"
    tile_w, tile_h = int(WIDTH * scale), int(HEIGHT * scale)
    rows = -(-len(frames) // columns)
    grid = np.full((rows * (tile_h + 4), columns * (tile_w + 4), 3), 40, np.uint8)
    for n, frame in enumerate(frames):
        tile = cv2.resize(warp(frame, calibration), (tile_w, tile_h), interpolation=cv2.INTER_AREA)
        cv2.putText(tile, str(n), (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        top, left = (n // columns) * (tile_h + 4), (n % columns) * (tile_w + 4)
        grid[top : top + tile_h, left : left + tile_w] = tile
    return grid


def main() -> None:
    parser = argparse.ArgumentParser(prog="rectify")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pattern").add_argument("out", type=Path)
    calibrate_parser = commands.add_parser("calibrate")
    calibrate_parser.add_argument("photo", type=Path)
    calibrate_parser.add_argument("calibration", type=Path)
    warp_parser = commands.add_parser("warp")
    warp_parser.add_argument("photo", type=Path)
    warp_parser.add_argument("calibration", type=Path)
    warp_parser.add_argument("out", type=Path)
    sheet_parser = commands.add_parser("sheet")
    sheet_parser.add_argument("calibration", type=Path)
    sheet_parser.add_argument("out", type=Path)
    sheet_parser.add_argument("frames", type=Path, nargs="+")
    args = parser.parse_args()

    try:
        if args.command == "pattern":
            cv2.imwrite(str(args.out), pattern())
        elif args.command == "calibrate":
            calibration = calibrate(_read(args.photo))
            args.calibration.write_text(json.dumps(calibration, indent=2))
            print(
                f"markers {calibration['markers']}, mirrored {calibration['mirrored']}, "
                f"error {calibration['error_px']} px"
            )
        elif args.command == "sheet":
            calibration = json.loads(args.calibration.read_text())
            cv2.imwrite(str(args.out), sheet([_read(frame) for frame in args.frames], calibration))
        else:
            cv2.imwrite(str(args.out), warp(_read(args.photo), json.loads(args.calibration.read_text())))
    except ValueError as error:
        sys.exit(f"rectify: {error}")


def _read(path: Path) -> np.ndarray:
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError(f"cannot read {path}")
    return image


if __name__ == "__main__":
    main()
