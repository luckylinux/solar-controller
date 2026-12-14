#!/usr/bin/env python

# Import Charger Library
import rectifier

# Import other Libraries
import time
import pprint

# Define Chargers
chargers = []
chargers.append("grid-charger-01")
chargers.append("grid-charger-02")
chargers.append("grid-charger-03")
chargers.append("grid-charger-04")
chargers.append("grid-charger-05")

# Loop
for index, charger in enumerate(chargers):
    # Echo
    print(f"Processing Charger {charger}")

    # Usually to set Parameters we do it like this
    # python ./rectifier.py --mode "set" --interface "$adapter" --voltage ${set_voltage} --current_value ${set_current}

    # Read Parameters
    sensors = rectifier.receive_can_message_oneshot(channel=charger)
    # rectifier.receive_can_message_oneshot(channel=charger)

    # Print Data
    pprint.pprint(sensors)

    # Separators
    print("=================================================================================")
    print("=================================================================================")

    # Wait a bit
    time.sleep(1.0)
