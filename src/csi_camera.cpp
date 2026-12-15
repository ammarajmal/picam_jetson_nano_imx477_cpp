// csi_camera.cpp: live view from a Raspberry Pi HQ camera (Sony IMX477) on a Jetson Nano.
//
// Frames are captured with NVIDIA's hardware-accelerated GStreamer pipeline
// (nvarguscamerasrc -> nvvidconv) and handed to OpenCV. Prints the measured frame rate.
//
// Usage: ./csi_camera [width] [height] [fps] [flip_method] [sensor_id]
//        defaults: 1280 720 60 2 0      (ESC to quit)
//
// Based on the JetsonHacks CSI-Camera example (MIT License, Copyright (c) 2019-2022 JetsonHacks):
// https://github.com/JetsonHacksNano/CSI-Camera

#include <chrono>
#include <iostream>
#include <string>

#include <opencv2/opencv.hpp>

namespace {

std::string gstreamer_pipeline(int width, int height, int fps, int flip_method, int sensor_id) {
    return "nvarguscamerasrc sensor-id=" + std::to_string(sensor_id) +
           " ! video/x-raw(memory:NVMM), width=(int)" + std::to_string(width) +
           ", height=(int)" + std::to_string(height) +
           ", framerate=(fraction)" + std::to_string(fps) + "/1" +
           " ! nvvidconv flip-method=" + std::to_string(flip_method) +
           " ! video/x-raw, format=(string)BGRx ! videoconvert"
           " ! video/x-raw, format=(string)BGR ! appsink drop=true max-buffers=1";
}

int arg_or(int argc, char** argv, int i, int fallback) {
    return argc > i ? std::stoi(argv[i]) : fallback;
}

}  // namespace

int main(int argc, char** argv) {
    const int width = arg_or(argc, argv, 1, 1280);
    const int height = arg_or(argc, argv, 2, 720);
    const int fps = arg_or(argc, argv, 3, 60);
    const int flip_method = arg_or(argc, argv, 4, 2);
    const int sensor_id = arg_or(argc, argv, 5, 0);

    const std::string pipeline = gstreamer_pipeline(width, height, fps, flip_method, sensor_id);
    std::cout << "Pipeline:\n  " << pipeline << "\n";

    cv::VideoCapture cap(pipeline, cv::CAP_GSTREAMER);
    if (!cap.isOpened()) {
        std::cerr << "Failed to open the CSI camera. Check the IMX477 driver and the ribbon cable.\n";
        return 1;
    }

    cv::namedWindow("IMX477", cv::WINDOW_AUTOSIZE);
    cv::Mat frame;
    int frames = 0;
    auto t0 = std::chrono::steady_clock::now();
    double measured_fps = 0.0;

    while (cap.read(frame)) {
        if (++frames == 30) {
            const auto t1 = std::chrono::steady_clock::now();
            measured_fps = frames / std::chrono::duration<double>(t1 - t0).count();
            frames = 0;
            t0 = t1;
        }
        cv::putText(frame, cv::format("%dx%d  %.1f fps", frame.cols, frame.rows, measured_fps),
                    {20, 40}, cv::FONT_HERSHEY_SIMPLEX, 1.0, {0, 255, 0}, 2);
        cv::imshow("IMX477", frame);
        if ((cv::waitKey(1) & 0xff) == 27) break;  // ESC
    }

    cap.release();
    cv::destroyAllWindows();
    return 0;
}
