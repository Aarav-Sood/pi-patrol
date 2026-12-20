# Pi Patrol

**A low-cost wildfire detection and characterization prototype using a Raspberry Pi, camera and environmental sensor.**

Pi Patrol is a student science and engineering project investigating whether inexpensive, locally processed image and environmental data can help identify visual signs of potential fire. It uses real-time computer vision to identify flame-like colors, a speaker to deliver a voice warning, and a DHT22 sensor to monitor ambient temperature and relative humidity.

The current implementation uses deterministic HSV color analysis rather than a trained machine-learning model. Temperature and humidity monitoring run independently of the camera algorithm.

> **Safety:** Pi Patrol is an experimental prototype, not a certified fire alarm or emergency detection system. Use safe, non-flame test targets or recorded fire imagery during development.

## 1. System architecture

```text
Camera Module                  DHT22 Sensor
      |                              |
   Picamera2                 Linux IIO Kernel Driver
      |                              |
  OpenCV + NumPy             temperatureKernel.py
      |                              |
  HSV color analysis          Temperature / humidity
      |                              |
  Noise filtering                    v
      |                        Terminal display
  Largest color region
      |
  Bounding box + classification
      |
  RED detected?
      | Yes
      v
  ALSA audio warning -> Speaker
```

The two programs operate independently. Environmental measurements do not currently affect the visual classification or trigger the audio alert.

## 2. Hardware and software

### Hardware

| Component | Purpose |
| --- | --- |
| Raspberry Pi 3 Model B+ | Runs the detection and sensor-monitoring programs |
| Raspberry Pi-compatible CSI camera | Captures live images for color analysis |
| DHT22 temperature and humidity sensor | Measures temperature and relative humidity |
| I2S audio amplifier and speaker | Produces an audible fire warning |
| microSD card and power supply | Stores and powers Raspberry Pi OS |
| Display or VNC session | Displays camera previews and terminal output |

The development platform is a Raspberry Pi 3B+ running 64-bit Raspberry Pi OS based on Debian 13 (Trixie). The camera's configured sensor mode must be supported by the installed camera module.

### Software

| Software | Purpose |
| --- | --- |
| Python 3 | Programming language |
| Picamera2 / libcamera | Camera configuration and frame capture |
| OpenCV (`cv2`) | Image processing, color segmentation, contours and visual display |
| NumPy | Color range arrays and image-processing kernels |
| Linux Industrial I/O (IIO) | Reads DHT22 sensor measurements through the kernel |
| ALSA (`aplay`) | Plays the voice alert through the speaker |
| eSpeak NG (optional) | Generates the voice alert WAV file |

## 3. Repository structure

```text
pi-patrol/
├── README.md
└── firedetect/
    ├── FireColorDetectWithSound.py
    └── temperatureKernel.py
```

This describes the two core scripts. Other experimental versions or calibration scripts may also be present in the repository. The home-directory audio file, `~/alert.wav`, is generated separately during setup.

## 4. How the code works

### FireColorDetectWithSound.py — real-time visual detection

The camera continuously captures frames and identifies the largest sufficiently sized region matching one of four predefined color categories.

1. Initialize the camera and configure its preview and sensor resolution.
2. Capture an image and convert it to HSV (Hue, Saturation, Value).
3. Create a binary mask for each color range using `cv2.inRange()`.
4. Reduce noise using median filtering, morphological closing and morphological opening.
5. Find external contours and reject regions smaller than the configured area threshold.
6. Select the largest remaining contour across all color categories.
7. Display the classification, current time and bounding box on the camera preview.
8. When the winning classification is RED, play the voice warning using a non-blocking audio subprocess, subject to a cooldown.

#### Color classification thresholds

OpenCV's HSV representation uses hue values from 0 to 179 for 8-bit images and saturation/value values from 0 to 255. The code uses the following inclusive threshold bounds:

| Classification | Hue (H) | Saturation (S) | Value (V) | Audible alert |
| --- | --- | --- | --- | --- |
| RED - Fire Alert | 0–12 or 165–180 | 80–255 | 60–255 | Yes |
| YELLOW - Possible Fire | 20–35 | 80–255 | 80–255 | No |
| GREEN - No Fire | 40–85 | 60–255 | 60–255 | No |
| BLUE - No Fire | 90–130 | 60–255 | 60–255 | No |
| No color detected | No qualifying region | — | — | No |

The ranges for red are split because red wraps around the hue scale. The upper threshold of 180 in the source simply includes the end of OpenCV's 8-bit hue range.

The labels describe a **color-based heuristic**, not a confirmed fire or proof that an environment is safe.

#### Main camera settings

| Setting | Value in source | Explanation |
| --- | --- | --- |
| `PREVIEW_SIZE` | 320 × 240 pixels | Resolution used for image processing |
| `SENSOR_MODE` | 1296 × 972 pixels | Requested camera sensor mode |
| `SENSOR_BIT_DEPTH` | 10 bits | Requested sensor mode bit depth |
| `FrameDurationLimits` | 66,666 microseconds | Approximately 15 camera frames/s requested |
| `DETECT_INTERVAL` | 0.12 seconds | Delay after each detection loop |
| `MIN_COLOR_AREA` | 1200 pixels² | Minimum qualifying contour area |
| `ALERT_COOLDOWN` | 15 seconds | Minimum interval between warning attempts |
| `ALERT_FILE` | `~/alert.wav` | Audio warning location |
| `AUDIO_DEVICE` | `plughw:CARD=sndrpihifiberry,DEV=0` | Configured ALSA output device |

The 0.12-second delay corresponds to an upper bound of roughly eight detection cycles per second before capture, processing and display overhead. Actual detection rate depends on system load.

#### Main functions

| Function | Description |
| --- | --- |
| `timestamp()` | Produces timestamps with millisecond precision for terminal messages |
| `build_color_mask(hsv, color_name)` | Builds and cleans a binary mask for the selected color |
| `detect_color(frame_bgr)` | Finds the dominant qualifying colored region, returning its label, bounding box and area |
| `main()` | Controls the camera, preview, classification loop, sound playback and resource cleanup |

The audio subprocess runs separately so playback does not intentionally block the camera loop. A warning is not started while another warning is still playing.

### temperatureKernel.py — environmental monitoring

This program reads the DHT22 sensor using the Linux kernel's IIO interface instead of a user-space GPIO pulse-timing library.

1. Find the first IIO device exposing `in_humidityrelative_input`.
2. Read temperature from `in_temp_input` and humidity from `in_humidityrelative_input`.
3. Convert milli-units to degrees Celsius and percentage relative humidity.
4. Convert Celsius to Fahrenheit using `F = C × 9/5 + 32`.
5. Print a timestamped reading to the terminal.
6. Retry failed sensor reads up to three times, waiting 2.2 seconds between failed attempts.
7. Wait five seconds before beginning the next measurement cycle.

| Setting | Value |
| --- | --- |
| `READ_INTERVAL` | 5.0 seconds |
| `RETRY_INTERVAL` | 2.2 seconds |
| `MAX_RETRIES` | 3 attempts |

The script uses Python's standard library only (`time` and `pathlib`). No additional Python DHT driver package is required for this kernel-based implementation.

## 5. Installation and configuration

### Step 1 — Download the repository

On the Raspberry Pi, open a terminal:

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone https://github.com/Aarav-Sood/pi-patrol.git
cd pi-patrol/firedetect
```

If you already have the project locally at `~/Projects/firedetect`, enter that directory instead. If the scripts are stored directly in the repository root, omit the final `/firedetect` directory component.

### Step 2 — Install dependencies

Use Raspberry Pi OS with the desktop environment, since the current camera script opens both Qt and OpenCV preview windows.

```bash
sudo apt update
sudo apt install -y git python3-picamera2 python3-opencv python3-numpy \
  python3-venv alsa-utils espeak-ng
```

Picamera2 depends on the Raspberry Pi system camera stack. Prefer the OS-provided packages rather than installing an isolated camera stack from pip.

You can run using the system Python or create a virtual environment that has access to system packages:

```bash
mkdir -p ~/venvs
python3 -m venv --system-site-packages ~/venvs/pi-patrol
source ~/venvs/pi-patrol/bin/activate
```

If an existing project virtual environment already has the necessary imports, use it instead.

Check the camera and imports:

```bash
rpicam-hello --list-cameras
python3 -c "import cv2, numpy; from picamera2 import Picamera2; print('Camera dependencies OK')"
```

### Step 3 — Configure DHT22

With the Raspberry Pi powered off, connect the DHT22 according to the particular sensor or breakout module's pinout. The project's GPIO configuration uses BCM GPIO4 (physical pin 7) for data. Use a compatible 3.3 V logic connection and the pull-up specified for the sensor module; never connect 5 V logic directly to a Raspberry Pi GPIO.

For a temporary test, if the overlay is not already active:

```bash
sudo dtoverlay dht11 gpiopin=4
ls /sys/bus/iio/devices/
```

Although the overlay is named `dht11`, the Raspberry Pi overlay supports DHT22-family sensors as well. To enable this on future boots, edit the existing boot configuration:

```bash
sudo nano /boot/firmware/config.txt
```

Add the following once in an applicable configuration section (do not add a duplicate if it is already configured):

```ini
dtoverlay=dht11,gpiopin=4
```

Save the file and reboot:

```bash
sudo reboot
```

Verify that the expected sensor files exist:

```bash
ls /sys/bus/iio/devices/iio:device*/in_temp_input
ls /sys/bus/iio/devices/iio:device*/in_humidityrelative_input
```

The IIO device number can vary between installations. The program discovers the sensor at runtime.

### Step 4 — Configure the audio warning

Set up the I2S amplifier using the appropriate overlay and wiring for your hardware. The current program expects the ALSA card named `sndrpihifiberry`. Check the audio configuration:

```bash
aplay -l
aplay -L
```

Generate a sample voice warning, or place an existing suitable WAV file in the home directory:

```bash
espeak-ng -w "$HOME/alert.wav" "Warning. Possible fire detected."
```

Test playback using the configured device:

```bash
aplay -D plughw:CARD=sndrpihifiberry,DEV=0 "$HOME/alert.wav"
```

If the card does not exist, determine the actual ALSA device from `aplay -L` and update `AUDIO_DEVICE` in the camera script accordingly.

## 6. Running the project

Open two separate terminals on the Raspberry Pi desktop (or a VNC session).

### Terminal 1 — Launch visual fire detection

```bash
cd ~/Projects/pi-patrol/firedetect
source ~/venvs/pi-patrol/bin/activate
python3 FireColorDetectWithSound.py
```

Use your actual project directory and environment if different. If using system Python, omit the activation command.

A camera window displays live video, the dominant color classification, a bounding box around the detected region and the current time. The terminal reports detection-state changes and audio playback events.

To exit, press **q** while the OpenCV preview has focus or **Ctrl+C** in the terminal.

### Terminal 2 — Launch temperature and humidity monitoring

```bash
cd ~/Projects/pi-patrol/firedetect
source ~/venvs/pi-patrol/bin/activate
python3 temperatureKernel.py
```

Example output format (illustrative values):

```text
12:00:05 | Temp: 22.1C / 71.8F | Humidity: 48.5% | Attempt: 1
12:00:10 | Temp: 22.2C / 72.0F | Humidity: 48.6% | Attempt: 1
```

Press **Ctrl+C** to stop monitoring.

For concurrent operation, keep both terminals running. If unexpected sensor errors or camera slowdowns appear, test each module separately before measuring combined operation.

## 7. Experimental testing

The following tests are proposed for the science project; they are not reported results.

| Test | How to evaluate |
| --- | --- |
| Color detection | Present safe red, yellow, green and blue targets under different lighting conditions |
| False positives | Test non-fire red objects and mixed-color scenes, recording incorrect warnings |
| Small-region rejection | Vary the visible size of a colored target to test the contour-area threshold |
| Detection latency | Measure elapsed time from target appearance to classification and warning |
| Audio cooldown | Verify that repeated red detections do not start overlapping alerts |
| Temperature accuracy | Compare readings against a reference thermometer at stable conditions |
| Humidity accuracy | Compare readings against a reference hygrometer |
| Concurrent operation | Run both scripts together and record sampling failures, responsiveness and system load |

Useful performance metrics include detection rate, false-positive rate, alert latency, temperature error, humidity error and successful sensor-reading percentage.

## 8. Troubleshooting

| Symptom | Suggested check |
| --- | --- |
| `ModuleNotFoundError: picamera2` | Install Raspberry Pi OS camera packages and use a virtual environment with system packages enabled |
| Camera fails to start | Check the camera ribbon cable, detected camera modes and requested sensor configuration |
| Preview window fails | Run within the Raspberry Pi graphical desktop or VNC session |
| `DHT22 kernel driver not detected` | Check the device-tree overlay, GPIO wiring and IIO sensor files |
| Intermittent DHT22 read failures | Check connections and pull-up, then allow the program's retry delay |
| No audio warning | Confirm `~/alert.wav` exists and that the ALSA device is correct |
| Red object is not classified as red | Check HSV thresholds, lighting, contour area and competing dominant colors |
| Repeated false alarms | Calibrate color thresholds and evaluate additional fire-specific features |

## 9. Current limitations and future development

- Color alone cannot reliably distinguish a real flame from a red object, sunlight or a reflection.
- The algorithm selects only the largest qualifying contour across the four color categories. A larger non-red region can suppress detection of a smaller red region.
- The current implementation does not detect smoke, estimate fire boundaries beyond the selected bounding box, or classify fire severity.
- Temperature and humidity are measured separately; combined sensor-fusion logic is a possible future enhancement.
- The programs do not currently store measurements in a CSV database or send remote notifications.
- Future work could explore motion and temporal flame features, adaptive thresholds, sensor fusion, systematic accuracy testing and energy-efficient outdoor deployment.

## 10. References

- [Raspberry Pi camera software documentation](https://www.raspberrypi.com/documentation/accessories/camera-software.html)
- [Picamera2 project](https://github.com/raspberrypi/picamera2)
- [Raspberry Pi boot configuration](https://www.raspberrypi.com/documentation/computers/config_txt.html)
- [Raspberry Pi device-tree overlays](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README)
- [OpenCV documentation](https://docs.opencv.org/)
- [NumPy documentation](https://numpy.org/doc/)

---

Pi Patrol is developed as an educational science and engineering research prototype.
