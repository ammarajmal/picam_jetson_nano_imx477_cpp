"""Hardware-free test: render a marker at a known pose with a virtual camera, then recover the pose."""
import importlib.util
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("aruco_pose", ROOT / "scripts" / "aruco_pose.py")
aruco_pose = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aruco_pose)

MARKER_MM = 100.0


def render_marker(camera_matrix, rvec, tvec, size=(640, 480)):
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_250)
    side = 400
    tag = cv2.aruco.generateImageMarker(dictionary, 7, side)
    tag = cv2.copyMakeBorder(tag, side // 4, side // 4, side // 4, side // 4, cv2.BORDER_CONSTANT, value=255)
    half = MARKER_MM / 2
    obj = np.array([[-half, half, 0], [half, half, 0], [half, -half, 0], [-half, -half, 0]], np.float32)
    img_pts, _ = cv2.projectPoints(obj, rvec, tvec, camera_matrix, None)
    b = side // 4
    src = np.array([[b, b], [b + side, b], [b + side, b + side], [b, b + side]], np.float32)
    H = cv2.getPerspectiveTransform(src, img_pts.reshape(4, 2).astype(np.float32))
    return cv2.warpPerspective(tag, H, size, borderValue=200)


def test_recovers_known_pose():
    camera_matrix, _ = aruco_pose.load_calibration(ROOT / "config" / "camera_calib_640x480.npy")
    # Marker facing the camera (180 deg about x), then tilted by a small rotation.
    facing = cv2.Rodrigues(np.array([np.pi, 0.0, 0.0]))[0]
    tilt = cv2.Rodrigues(np.array([0.25, -0.15, 0.05]))[0]
    rvec_true = cv2.Rodrigues(tilt @ facing)[0].ravel()
    tvec_true = np.array([20.0, -10.0, 600.0])
    image = render_marker(camera_matrix, rvec_true, tvec_true)

    detect = aruco_pose.make_detector("DICT_4X4_250")
    poses, _, ids = aruco_pose.marker_poses(image, detect, MARKER_MM, camera_matrix, np.zeros(5))

    assert ids is not None and len(poses) == 1 and poses[0][0] == 7
    _, rvec, tvec = poses[0]
    assert np.linalg.norm(tvec - tvec_true) / np.linalg.norm(tvec_true) < 0.01  # < 1 % range error
    angle = np.degrees(np.linalg.norm(cv2.Rodrigues(cv2.Rodrigues(rvec)[0].T @ cv2.Rodrigues(rvec_true)[0])[0]))
    assert angle < 2.0  # degrees
