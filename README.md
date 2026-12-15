<div align="center">

# IMX477 on Jetson Nano: CSI Capture & ArUco Pose Estimation

**Low-cost embedded vision node:** Raspberry Pi HQ camera (Sony IMX477) on an NVIDIA Jetson Nano,
hardware-accelerated capture in C++, and real-time marker pose estimation in Python.

![C++](https://img.shields.io/badge/C++-14-00599C?style=flat&logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3-3776AB?style=flat&logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-5C3EE8?style=flat&logo=opencv&logoColor=white)
![Jetson](https://img.shields.io/badge/NVIDIA-Jetson_Nano-76B900?style=flat&logo=nvidia&logoColor=white)
![GStreamer](https://img.shields.io/badge/GStreamer-nvarguscamerasrc-FF3131?style=flat)

</div>

<table>
<tr>
<td width="62%"><img src="docs/jetson_nano_rig.jpg" alt="Jetson Nano with Raspberry Pi HQ camera on a tripod"></td>
<td width="38%"><img src="docs/demo_pose.png" alt="Detected ArUco marker with pose axes"></td>
</tr>
<tr>
<td align="center"><sub>Test rig: Jetson Nano, IMX477 HQ camera with C-mount lens</sub></td>
<td align="center"><sub>Marker detection and 6-DoF pose (synthetic test image)</sub></td>
</tr>
</table>

## Why

I built this node while exploring low-cost embedded hardware for my PhD multi-camera displacement system: could a **small edge device with a CSI camera** replace a PC-tethered camera for marker tracking? It covers the two parts that matter on an edge device: getting frames off the CSI sensor efficiently, and turning them into marker poses.

## What's inside

| Component | File | What it does |
|---|---|---|
| CSI capture (C++) | `src/csi_camera.cpp` | `nvarguscamerasrc → nvvidconv` GStreamer pipeline into OpenCV, with resolution/fps/flip/sensor arguments and a measured-fps overlay |
| Marker pose (Python) | `scripts/aruco_pose.py` | ArUco detection + `solvePnP` (IPPE-square) per marker; works with the CSI camera, a USB camera, a video or an image; prints or draws the pose |
| Calibration | `config/camera_calib_640x480.npy` | Camera matrix and distortion coefficients (640 × 480) |
| Test | `tests/test_aruco_pose.py` | Hardware-free check: renders a marker at a known pose and asserts that the recovered pose is within 1 % range and 2° rotation |

```text
IMX477 ──CSI──► nvarguscamerasrc ──► nvvidconv (GPU) ──► OpenCV BGR frame
                                                          │
                                       ArUco detect ──► solvePnP (IPPE) ──► pose (x, y, z, R)
```

## Quick start

**1. Camera driver.** The IMX477 needs the RidgeRun driver on the Jetson Nano: [NVIDIA-Jetson-IMX477-RPIV3](https://github.com/RidgeRun/NVIDIA-Jetson-IMX477-RPIV3).

**2. Live CSI view (C++)**
```bash
git clone https://github.com/ammarajmal/picam_jetson_nano_imx477_cpp.git && cd picam_jetson_nano_imx477_cpp
cmake -S . -B build && cmake --build build
./build/csi_camera 1280 720 60     # width height fps [flip] [sensor_id]; ESC to quit
```

**3. Marker pose (Python)**
```bash
python3 scripts/aruco_pose.py --source csi --marker-size 100          # live, on the Jetson
python3 scripts/aruco_pose.py --source 0                              # any USB camera
python3 scripts/aruco_pose.py --source frame.png --no-display         # one image, print pose
```

**4. Test (any computer)**
```bash
python3 -m pytest -q tests
```

## Notes

- Recalibrate for each resolution and lens (e.g. with a ChArUco board); the included calibration is for 640 × 480.
- Pose is reported in the marker-size units you pass (`--marker-size 100` means millimetres for a 100 mm marker).

## Credits

`src/csi_camera.cpp` builds on the JetsonHacks [CSI-Camera](https://github.com/JetsonHacksNano/CSI-Camera) example (MIT License).

---

**Ammar Ajmal**, PhD · Robotics Perception & Computer Vision Engineer
[LinkedIn](https://www.linkedin.com/in/ammarajmal) · [Google Scholar](https://scholar.google.com/citations?user=x70zFbcAAAAJ) · [GitHub](https://github.com/ammarajmal)
