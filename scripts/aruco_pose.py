#!/usr/bin/env python3
"""Real-time ArUco marker pose estimation from a Jetson CSI camera, a USB camera or an image.

Examples
--------
    python3 scripts/aruco_pose.py --source csi                    # IMX477 on Jetson Nano
    python3 scripts/aruco_pose.py --source 0                      # USB camera index 0
    python3 scripts/aruco_pose.py --source frame.png --no-display # single image, print pose

The calibration file holds two arrays saved one after the other with np.save:
the 3x3 camera matrix, then the distortion coefficients.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def csi_pipeline(width: int, height: int, fps: int, flip: int = 2, sensor_id: int = 0) -> str:
    """GStreamer pipeline for a CSI camera on a Jetson (nvarguscamerasrc)."""
    return (
        f"nvarguscamerasrc sensor-id={sensor_id} ! video/x-raw(memory:NVMM), "
        f"width=(int){width}, height=(int){height}, framerate=(fraction){fps}/1 ! "
        f"nvvidconv flip-method={flip} ! video/x-raw, format=(string)BGRx ! videoconvert ! "
        "video/x-raw, format=(string)BGR ! appsink drop=true max-buffers=1"
    )


def load_calibration(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with open(path, "rb") as f:
        camera_matrix = np.load(f)
        dist_coeffs = np.load(f)
    return camera_matrix, dist_coeffs


def make_detector(dictionary_name: str):
    dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dictionary_name))
    if hasattr(cv2.aruco, "ArucoDetector"):  # OpenCV >= 4.7
        detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())
        return detector.detectMarkers
    params = cv2.aruco.DetectorParameters_create()
    return lambda gray: cv2.aruco.detectMarkers(gray, dictionary, parameters=params)


def marker_poses(gray, detect, marker_size, camera_matrix, dist_coeffs):
    """Return [(id, rvec, tvec)] for every detected marker (tvec in the units of marker_size)."""
    corners, ids, _ = detect(gray)
    if ids is None:
        return [], corners, ids
    half = marker_size / 2.0
    object_points = np.array(
        [[-half, half, 0], [half, half, 0], [half, -half, 0], [-half, -half, 0]], dtype=np.float32
    )
    poses = []
    for marker_id, c in zip(ids.ravel(), corners):
        ok, rvec, tvec = cv2.solvePnP(
            object_points, c.reshape(4, 2), camera_matrix, dist_coeffs, flags=cv2.SOLVEPNP_IPPE_SQUARE
        )
        if ok:
            poses.append((int(marker_id), rvec.ravel(), tvec.ravel()))
    return poses, corners, ids


def camera_position_in_marker_frame(rvec, tvec):
    rotation, _ = cv2.Rodrigues(rvec)
    return -rotation.T @ tvec


def draw(frame, poses, corners, ids, camera_matrix, dist_coeffs, marker_size, fps=None):
    if ids is not None:
        cv2.aruco.drawDetectedMarkers(frame, corners, ids)
    for marker_id, rvec, tvec in poses:
        cv2.drawFrameAxes(frame, camera_matrix, dist_coeffs, rvec, tvec, marker_size * 0.6)
        x, y, z = tvec
        cv2.putText(frame, f"id {marker_id}: x={x:.0f} y={y:.0f} z={z:.0f}", (10, frame.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)
    if fps is not None:
        cv2.putText(frame, f"{fps:.1f} fps", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)


def open_source(source: str, width: int, height: int, fps: int):
    if source == "csi":
        return cv2.VideoCapture(csi_pipeline(width, height, fps), cv2.CAP_GSTREAMER)
    if source.isdigit():
        cap = cv2.VideoCapture(int(source))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        return cap
    return cv2.VideoCapture(source)  # video file or image


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default="csi", help="'csi', a camera index, or an image/video path")
    ap.add_argument("--calib", type=Path, default=ROOT / "config" / "camera_calib_640x480.npy")
    ap.add_argument("--marker-size", type=float, default=100.0, help="marker side length (output units, e.g. mm)")
    ap.add_argument("--dict", default="DICT_4X4_250", help="ArUco dictionary name")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--no-display", action="store_true", help="print poses instead of showing a window")
    args = ap.parse_args()

    camera_matrix, dist_coeffs = load_calibration(args.calib)
    detect = make_detector(args.dict)
    cap = open_source(args.source, args.width, args.height, args.fps)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open source: {args.source}")

    last = time.perf_counter()
    fps = 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        poses, corners, ids = marker_poses(gray, detect, args.marker_size, camera_matrix, dist_coeffs)

        now = time.perf_counter()
        fps = 0.9 * fps + 0.1 / max(now - last, 1e-6)
        last = now

        if args.no_display:
            for marker_id, rvec, tvec in poses:
                cam = camera_position_in_marker_frame(rvec, tvec)
                print(f"id={marker_id} tvec={np.round(tvec, 1).tolist()} camera_in_marker={np.round(cam, 1).tolist()}")
            if not args.source.isdigit() and args.source != "csi" and cap.get(cv2.CAP_PROP_FRAME_COUNT) <= 1:
                break
            continue

        draw(frame, poses, corners, ids, camera_matrix, dist_coeffs, args.marker_size, fps)
        cv2.imshow("ArUco pose", frame)
        if (cv2.waitKey(1) & 0xFF) == 27:
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
