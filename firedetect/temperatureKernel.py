import time
from pathlib import Path

# Author : Aarav Sood
# Date Jan 27

READ_INTERVAL = 5.0
RETRY_INTERVAL = 2.2
MAX_RETRIES = 3

# Locate the DHT22 sensor
sensor = next(
    Path("/sys/bus/iio/devices").glob(
        "iio:device*/in_humidityrelative_input"
    ),
    None
)

if sensor is None:
    raise SystemExit("DHT22 kernel driver not detected.")

sensor = sensor.parent

def read_sensor():
    temp_c = int(
        (sensor / "in_temp_input").read_text()
    ) / 1000

    humidity = int(
        (sensor / "in_humidityrelative_input").read_text()
    ) / 1000

    return temp_c, humidity

try:
    while True:

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                temp_c, humidity = read_sensor()
                temp_f = temp_c * 9 / 5 + 32

                current_time = time.strftime("%H:%M:%S")

                print(
                    f"{current_time} | "
                    f"Temp: {temp_c:.1f}C / "
                    f"{temp_f:.1f}F | "
                    f"Humidity: {humidity:.1f}% | "
                    f"Attempt: {attempt}",
                    flush=True
                )

                break

            except (OSError, ValueError) as e:
                if attempt == MAX_RETRIES:
                    print(
                        f"{time.strftime('%H:%M:%S')} | "
                        f"Sensor unavailable: {e}",
                        flush=True
                    )
                else:
                    time.sleep(RETRY_INTERVAL)

        time.sleep(READ_INTERVAL)

except KeyboardInterrupt:
    print("\nTemperature monitoring stopped.")
