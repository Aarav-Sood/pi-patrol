import time
import subprocess
from pathlib import Path
import cv2
import numpy as np
from datetime import datetime

from picamera2 import Picamera2, Preview

# -----------------------------
# SETTINGS
# -----------------------------
PREVIEW_SIZE = (320, 240)
SENSOR_MODE = (1296, 972)
SENSOR_BIT_DEPTH = 10

DETECT_INTERVAL = 0.12   # about 8 detections/sec
MIN_COLOR_AREA = 1200    # ignore tiny blobs / noise

WINDOW_TEXT_COLOR = (255, 255, 0)
BOX_COLOR = (0, 255, 0)

# Speaker settings
ALERT_FILE = Path.home() / "alert.wav"
AUDIO_DEVICE = "plughw:CARD=sndrpihifiberry,DEV=0"
ALERT_COOLDOWN = 15.0  # seconds between warnings


def timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


# -----------------------------
# COLOR RANGES IN HSV
# -----------------------------
COLOR_RANGES = {
    "RED - Fire Alert": [
        (np.array([0, 80, 60]), np.array([12, 255, 255])),
        (np.array([165, 80, 60]), np.array([180, 255, 255]))
    ],
    "GREEN - No Fire": [
        (np.array([40, 60, 60]), np.array([85, 255, 255]))
    ],
    "YELLOW- Possible Fire": [
        (np.array([20, 80, 80]), np.array([35, 255, 255]))
    ],
    "BLUE- No Fire": [
        (np.array([90, 60, 60]), np.array([130, 255, 255]))
    ]
}


# -----------------------------
# BUILD MASK FOR ONE COLOR
# -----------------------------
def build_color_mask(hsv, color_name):
    ranges = COLOR_RANGES[color_name]

    mask = None
    for lower, upper in ranges:
        part = cv2.inRange(hsv, lower, upper)
        mask = part if mask is None else cv2.bitwise_or(mask, part)

    # Clean up noise
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.medianBlur(mask, 5)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

    return mask


# -----------------------------
# DETECT DOMINANT COLOR
# -----------------------------
def detect_color(frame_bgr):
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

    best_color = "No color detected"
    best_area = 0
    best_box = None

    for color_name in COLOR_RANGES:
        mask = build_color_mask(hsv, color_name)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < MIN_COLOR_AREA:
                continue

            if area > best_area:
                x, y, w, h = cv2.boundingRect(cnt)
                best_area = area
                best_color = color_name
                best_box = (x, y, w, h)

    return best_color, best_box, best_area


# -----------------------------
# MAIN
# -----------------------------
def main():
    picam2 = Picamera2()

    config = picam2.create_preview_configuration(
        main={"size": PREVIEW_SIZE, "format": "RGB888"},
        buffer_count=2,
        sensor={"output_size": SENSOR_MODE, "bit_depth": SENSOR_BIT_DEPTH},
        controls={
            "FrameDurationLimits": (66666, 66666)   # ~15 fps
        }
    )
    picam2.configure(config)

    picam2.start_preview(Preview.QT)
    picam2.start()
    time.sleep(0.8)

    print(f"{timestamp()} | Camera started")
    print(f"{timestamp()} | Detecting: RED, GREEN, YELLOW, BLUE")
    print(f"{timestamp()} | Close with Ctrl+C in terminal")

    last_terminal_state = None
    last_alert_time = -float("inf")
    audio_process = None

    if not ALERT_FILE.is_file():
        print(f"{timestamp()} | Speaker warning: {ALERT_FILE} not found")

    try:
        while True:
            frame = picam2.capture_array("main")

            color_name, box, area = detect_color(frame)

            # Check whether the previous alert has finished.
            if audio_process is not None and audio_process.poll() is not None:
                if audio_process.returncode != 0:
                    print(f"{timestamp()} | Audio playback failed "
                          f"(exit {audio_process.returncode})")
                audio_process = None

            # Play the voice alert for RED only, without pausing the camera.
            now = time.monotonic()
            if (
                color_name == "RED - Fire Alert"
                and audio_process is None
                and now - last_alert_time >= ALERT_COOLDOWN
                and ALERT_FILE.is_file()
            ):
                last_alert_time = now
                try:
                    audio_process = subprocess.Popen([
                        "aplay", "-q", "-D", AUDIO_DEVICE, str(ALERT_FILE)
                    ])
                    print(f"{timestamp()} | Playing fire warning")
                except OSError as e:
                    print(f"{timestamp()} | Speaker error: {e}")

            # Draw color text
            cv2.putText(
                frame,
                color_name,
                (10, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                WINDOW_TEXT_COLOR,
                2
            )

            # Draw current time
            cv2.putText(
                frame,
                datetime.now().strftime("%H:%M:%S"),
                (10, 45),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1
            )

            # Draw box around detected color region
            if box is not None:
                x, y, w, h = box
                cv2.rectangle(frame, (x, y), (x + w, y + h), BOX_COLOR, 2)

            # Show preview in OpenCV window
            cv2.imshow("Color Preview", frame)

            terminal_state = f"{color_name} | area={int(area)}"
            if terminal_state != last_terminal_state:
                print(f"{timestamp()} | {terminal_state}")
                last_terminal_state = terminal_state

            # Press q to quit
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

            time.sleep(DETECT_INTERVAL)

    except KeyboardInterrupt:
        pass
    finally:
        if audio_process is not None and audio_process.poll() is None:
            audio_process.terminate()
            try:
                audio_process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                audio_process.kill()
                audio_process.wait()

        try:
            picam2.stop()
        except Exception:
            pass
        cv2.destroyAllWindows()
        print(f"{timestamp()} | Camera stopped")


if __name__ == "__main__":
    main()
