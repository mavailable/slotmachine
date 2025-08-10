# Slot Machine Escape‑Game – Raspberry Pi Deployment Guide

This repository contains a complete implementation of an interactive
five‑reel slot machine designed for escape‑game scenarios. The system
is built to run on a Raspberry Pi 4 or 5 and is composed of a
TypeScript/React frontend served in kiosk mode by a Python/FastAPI
backend. Hardware interaction is abstracted via a HAL that reuses
the same libraries and GPIO mapping as the original
`escape‑game‑machine` project.

## Prerequisites

* A Raspberry Pi 4 or 5 running a recent Raspberry Pi OS Lite.
* Network connectivity and SSH access to the Pi.
* The following hardware wired according to the reference design:
  * Six push buttons connected between GPIO pins 5, 6, 22, 23, 17, 16
    and GND (internal pull‑ups enabled).
  * Six 12 V LEDs (via MOSFETs) driven by GPIO pins 27, 21, 4, 19,
    20, 12.
  * A 12 V electromagnetic lock controlled on GPIO 13 (active low).
  * An MFRC522 RFID reader connected on SPI (SCLK=11, MOSI=10,
    MISO=9, CS=8, RST=25).
  * A WS2815 LED strip powered at 12 V with the data signal on
    GPIO 18 and a common ground between the strip and the Pi.

## System preparation

1. **Update and upgrade the OS** (run as `pi`):

   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

2. **Install required system packages**. These include Python 3.11,
   virtualenv support, Node.js for building the frontend, GPIO and
   SPI libraries and any additional native dependencies required by
   the rpi_ws281x and mfrc522 drivers:

   ```bash
   sudo apt install -y git python3.11 python3.11-venv python3-pip \
     nodejs npm \
     raspi-config \
     libopenjp2-7 \
     pigpio
   ```

   Adjust the package list if the reference hardware project requires
   additional libraries.

3. **Enable hardware interfaces** using `raspi-config`:

   ```bash
   sudo raspi-config
   ```

   Navigate to *Interface Options* and enable **SPI** and **I2C**.
   Some drivers may also require the **Serial Port** or **1‑Wire** to
   remain disabled. Follow the instructions from the reference
   repository if in doubt. After changing settings, reboot when
   prompted.

4. **Add the `pi` user to required groups** to access GPIO and
   peripherals without `sudo`:

   ```bash
   sudo usermod -aG gpio,spi,i2c pi
   ```

   Log out and back in to apply the new group memberships.

5. **Start `pigpiod`** if required by the `rpi_ws281x` library:

   ```bash
   sudo systemctl enable pigpiod
   sudo systemctl start pigpiod
   ```

## Clone and set up the repository

Clone this repository on the Raspberry Pi and create a virtual
environment for the backend:

```bash
cd /home/pi
git clone <REPO_ORIGIN>/slotmachine.git
cd slotmachine
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Build the frontend

The frontend lives under `third_party/slot_ui` and this repository
also contains a minimal prebuilt interface under `static/`.  To
prepare the UI for deployment, run the provided build script:

```bash
bash scripts/build_front.sh
```

If the environment has Node.js available and `package.json` and
`package‑lock.json` exist under `third_party/slot_ui`, the script
will run `npm ci` and `npm run build` to produce a React/TypeScript
build.  The compiled files are then copied into the top‑level
`static/` directory for FastAPI to serve.

On systems without Node.js or when network access to npm is not
available (common on isolated Raspberry Pi deployments), the script
falls back to copying a prebuilt static HTML file from
`slotmachine/static/` into `static/`.  This minimal interface uses
plain JavaScript to connect to the WebSocket and display the game
state; no npm installation or build step is required in that case.

## Configuration

Edit `config.yaml` to customise the server binding, credit API
endpoint, retry behaviour and game parameters (bet amount, spin
duration, locking rules, symbol set). The hardware mapping is **not**
defined in the YAML; it is hard coded in `app/hal/io_map.py` and must
match the wiring of your machine【333502167890114†L14-L21】. If you need to modify the mapping for a
different hardware layout, change `io_map.py` accordingly and update
the comments to reflect the source of truth.

The payout table is defined in `payouts.yaml`. Each pattern specifies
a win amount and matching rules; the order of resolution is given by
`resolution_order`. Adjust the table to fit your game design.

## Install as a systemd service

To run the backend as a service that starts on boot, copy the
provided unit file and reload systemd:

```bash
sudo bash scripts/install_service.sh
sudo systemctl daemon-reload
sudo systemctl enable --now slot-backend
```

Check the status of the service and view logs:

```bash
sudo systemctl status slot-backend
journalctl -u slot-backend -f
```

The service executes the backend with Uvicorn on port 8080 and serves
the built frontend on `/`.

## Hardware testing

Before deploying in production, run the quick hardware tests provided
in `scripts/test_gpio.py`:

```bash
source .venv/bin/activate
python scripts/test_gpio.py
```

The script toggles the LEDs, pulses the lock, starts the LED strip
idle animation and prints messages when buttons are pressed or RFID
tags are presented/removed. Use it to verify your wiring and
permissions. If running on a laptop without the hardware attached it
will simply print warnings.

## Development and testing

This project includes unit tests under `tests/` covering the game
state machine, payout evaluation, credit client behaviour and
WebSocket contract. Use `pytest` to run the tests locally:

```bash
source .venv/bin/activate
pytest -q
```

To develop without hardware, instantiate the game engine with
`app.hal.mock_hal.MockHAL` instead of the real HAL. The mock prints
actions to the console and maintains an in‑memory credit ledger.

## Troubleshooting

* **Permission errors on GPIO/SPI** – Ensure the `pi` user is in the
  `gpio`, `spi` and `i2c` groups and that required interfaces are
  enabled in `raspi-config`. Some drivers (e.g. `rpi_ws281x`) still
  require root; in that case run the service with `sudo` or via
  `pigpiod` as shown above.
* **LED strip does not light up** – The WS2815 strip requires a
  dedicated 12 V power supply. Check that the strip's ground is
  common with the Pi and that you are using GPIO 18 for data. The
  `rpi_ws281x` library must run with root privileges because it
  accesses `/dev/mem`.
* **RFID reader not detected** – Verify that the SPI interface is
  enabled and that the MFRC522 module is wired correctly. The
  `mfrc522` Python package may need to be installed system‑wide.
* **Credit API unreachable** – In strict mode the game refuses to
  start a spin if it cannot debit the player's credit. Use tolerant
  mode with an offline quota to allow limited play when the API is
  unavailable.
* **Buttons bounce or double trigger** – The buttons are configured
  with internal pull‑ups and falling edge detection. A software
  debounce of 50 ms is applied. If you experience spurious presses
  increase the debounce time in `Buttons`.

## Updating the software

To deploy new versions of the code or frontend:

```bash
cd /home/pi/slotmachine
git pull
source .venv/bin/activate
pip install -r requirements.txt
bash scripts/build_front.sh
sudo systemctl restart slot-backend
```

Always rebuild the frontend after updating any TypeScript/React files.
If you change the service unit or systemd configuration, reload the
daemon with `sudo systemctl daemon-reload`.

## Security considerations

* Keep the central credit API on an isolated LAN segment. Do not
  expose the backend or credit service to the public internet.
* Store API keys and secrets in environment variables or secure
  configuration files; avoid committing secrets to version control.
* Limit the activation duration of the lock to prevent overheating.
  The default is 2 seconds and should not be increased unless the
  hardware supports it.
* Monitor system logs and temperatures if the machine is used for
  extended periods in a live escape game.

## Contributing

Contributions to this project are welcome. Please ensure that any
changes to the GPIO mapping or library usage remain consistent with
the upstream reference. All new code should be formatted with
`black`, linted with `ruff` and type checked with `mypy`.