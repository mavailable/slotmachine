"""GPIO and SPI mapping constants for the escape‑game slot machine.

These values are **copied verbatim** from the reference repository
``escape‑game‑machine``. Any deviation from these pin assignments
should be considered a bug. See the upstream project's
``README.md`` for details on the hardware connections【333502167890114†L14-L21】. The mapping
includes six buttons, six LEDs, a lock, an RFID reader over SPI and
a WS2815 LED strip. Do not modify these values unless the hardware
changes in the original design.
"""

# Buttons (BCM numbers) – 1..5 lock reels, 6th is Start
BUTTON_PINS = [5, 6, 22, 23, 17, 16]

# LEDs 12 V via MOSFET (BCM numbers)
LED_PINS = [27, 21, 4, 19, 20, 12]

# Lock (electromagnetic lock) – BCM number
LOCK_PIN = 13

# RFID MFRC522 SPI pin mapping
SPI_SCLK = 11  # GPIO11
SPI_MOSI = 10  # GPIO10
SPI_MISO = 9   # GPIO9
SPI_CS = 8     # GPIO8 (Chip Select)
RFID_RST = 25  # GPIO25 (Reset)

# WS2815 LED strip – PWM pin
STRIP_PIN = 18  # GPIO18 is mandatory for rpi_ws281x on Pi