import sys
import can
import struct
import subprocess
import time
import argparse

# CAN stuff
ARBITRATION_ID = 0x0607FF83
ARBITRATION_ID_READ = 0x06000783
BITRATE = 125000

# individual properties to read out, data: 0x01, 0xF0, 0x00, p, 0x00, 0x00, 0x00, 0x00 with p:
# 01 : output voltage
# 02 : output current
# 03 : output current limit
# 04 : temperature in C
# 05 : supply voltage
READ_COMMANDS = [0x01, 0x02, 0x03, 0x04, 0x05]

# Reads all of the above and a few more at once
READ_ALL = [0x00, 0xF0, 0x00, 0x80, 0x46, 0xA5, 0x34, 0x00]

# 62.5A is the nominal current of Emerson/Vertiv R48-3000e and corresponds to 121%
OUTPUT_CURRENT_RATED_VALUE = 62.5
OUTPUT_CURRENT_RATED_PERCENTAGE_MIN = 10
OUTPUT_CURRENT_RATED_PERCENTAGE_MAX = 121
OUTPUT_CURRENT_RATED_PERCENTAGE = 121
OUTPUT_VOLTAGE_MIN = 41.0
OUTPUT_VOLTAGE_MAX = 58.5
OUTPUT_CURRENT_MIN = 5.5 # 10%, rounded up to nearest 0.5V
OUTPUT_CURRENT_MAX = OUTPUT_CURRENT_RATED_VALUE

# Initialize sensors Dictionary as global Variable
sensors = {}
sensors["Output_Voltage"] = 0.0
sensors["Output_Current"] = 0.0
sensors["Output_Current_Limit_Relative"] = 0.0
sensors["Output_Current_Limit_Absolute"] = 0.0
sensors["Input_Voltage"] = 0.0
sensors["Temperature"] = 0.0


# needs root/sudo access, or configure this part on the OS
def config(channel):
    """Configure the CAN interface."""
    try:
        subprocess.call(['ip', 'link', 'set', 'down', channel])
        subprocess.call(['ip', 'link', 'set', channel, 'type', 'can', 'bitrate', str(BITRATE), 'restart-ms', '1500'])
        subprocess.call(['ip', 'link', 'set', 'up', channel])
    except subprocess.CalledProcessError as e:
        print(f"Failed to configure CAN interface {channel}: {e}")

# Converts a few possible strings to boolean
def str_to_bool(value):
    """Parse string to boolean (case-insensitive)."""
    if isinstance(value, bool):
        return value
    if value.lower() in {'true', 't', 'yes', '1'}:
        return True
    elif value.lower() in {'false', 'f', 'no', '0'}:
        return False
    else:
        raise argparse.ArgumentTypeError(f"Invalid boolean value: {value}")

# To convert floating point units to 4 bytes in a bytearray
def float_to_bytearray(f):
    value = hex(struct.unpack('<I', struct.pack('<f', f))[0])
    return bytearray.fromhex(value.lstrip('0x').rstrip('L'))

# Check if options passed are within accepted range
def validate_range(value, min_val, max_val, name):
    """Validate that a value is within the specified range."""
    # if not (min_val <= value <= max_val):
    #     # Fail Hard
    #     # raise ValueError(f"{name} must be between {min_val} and {max_val}. Got {value}.")

    # Check if Value is within allowed Range
    if not (min_val <= value <= max_val):
        print(f"{name} must be between {min_val} and {max_val}. Got {value}.")

    if value > max_val:
        print(f"Forcing {name} = {max_val} to keep going (avoid Hard Failures)")
        value = max_val
    elif value < min_val:
        print(f"Forcing {name} = {min_val} to keep going (avoid Hard Failures)")
        value = min_val

    return value

# Get the bus and send data to the specified CAN bus
def send_can_message(channel, data):
    try:
        # with can.interface.Bus(bustype='socketcan', channel=channel, bitrate=BITRATE) as bus:
        with can.interface.Bus(interface='socketcan', channel=channel, bitrate=BITRATE) as bus:
            msg = can.Message(arbitration_id=ARBITRATION_ID, data=data, is_extended_id=True)
            bus.send(msg)
            print(f"Command sent on {bus.channel_info}")
    except can.CanError as e:
        print(f"CAN message send error: {e}")

# CAN message receiver loop
def receive_can_message_loop(channel) -> None:
    """Receive and print messages from the CAN bus."""
    try:
        # with can.interface.Bus(receive_own_messages=True, bustype='socketcan', channel=channel, bitrate=BITRATE) as bus:
        with can.interface.Bus(receive_own_messages=True, interface='socketcan', channel=channel, bitrate=BITRATE) as bus:
            #print_listener = can.Printer()
            #can.Notifier(bus, [print_listener])
            notifier = can.Notifier(bus, [can_listener])

            # Keep sending requests for all data every second
            while True:
                # Individually
                #for p in READ_COMMANDS:
                #    data = [0x01, 0xF0, 0x00, p, 0x00, 0x00, 0x00, 0x00]
                #    msg = can.Message(arbitration_id=ARBITRATION_ID_READ, data=data, is_extended_id=True)
                #    bus.send(msg)
                #    time.sleep(0.1)

                # All at once
                msg = can.Message(arbitration_id=ARBITRATION_ID_READ, data=READ_ALL, is_extended_id=True)
                bus.send(msg)

                # Wait a bit for the CAN Message Exchange to take Place
                time.sleep(1.0)
    except can.CanError as e:
        print(f"CAN message receive error: {e}")
    finally:
        # Stop the notifier before the 'with' block exits in order to avoid Python Crashes
        notifier.stop()

# CAN message receiver oneshot
def receive_can_message_oneshot(channel) -> dict:
    global sensors

    """Receive and print messages from the CAN bus."""
    try:
        # with can.interface.Bus(receive_own_messages=True, bustype='socketcan', channel=channel, bitrate=BITRATE) as bus:
        with can.interface.Bus(receive_own_messages=True, interface='socketcan', channel=channel, bitrate=BITRATE) as bus:
            #print_listener = can.Printer()
            #can.Notifier(bus, [print_listener])
            notifier = can.Notifier(bus, [can_listener])

            # Oneshot
            # Individually
            #for p in READ_COMMANDS:
            #    data = [0x01, 0xF0, 0x00, p, 0x00, 0x00, 0x00, 0x00]
            #    msg = can.Message(arbitration_id=ARBITRATION_ID_READ, data=data, is_extended_id=True)
            #    bus.send(msg)
            #    time.sleep(0.1)

            # All at once
            msg = can.Message(arbitration_id=ARBITRATION_ID_READ, data=READ_ALL, is_extended_id=True)
            bus.send(msg)

            # Wait a bit for the CAN Message Exchange to take Place
            time.sleep(1.0)

            # Stop the notifier before the 'with' block exits in order to avoid Python Crashes
            notifier.stop()

            # Return Sensors Readings
            return sensors
    except can.CanError as e:
        print(f"CAN message receive error: {e}")


# CAN receiver listener
def can_listener(msg):
    # Allow Function to modify Global Variable
    global sensors

    """Process received CAN messages."""
    # Is it a response to our request
    if msg.data[0] == 0x41:
        # Convert value to float (it's the same for all)
        val = struct.unpack('>f', msg.data[4:8])[0]

        # Check what data it is
        match msg.data[3]:
            case 0x01:
                # Echo
                # print(f"Vout (VDC): {val}")

                # Store Data in Dictionary
                sensors["Output_Voltage"] = val
            case 0x02:
                # Echo
                # print(f"Iout (IDC): {val}")

                # Store Data in Dictionary
                sensors["Output_Current"] = val
            case 0x03:
                # Convert Relative to Absolute
                Iout_Limit_Relative = val
                # Iout_Limit_Absolute = Iout_Limit_Relative * OUTPUT_CURRENT_RATED_VALUE * 100.0 / OUTPUT_CURRENT_RATED_PERCENTAGE_MAX
                Iout_Limit_Absolute = Iout_Limit_Relative * OUTPUT_CURRENT_RATED_VALUE * 100.0 / OUTPUT_CURRENT_RATED_PERCENTAGE_MAX
                # Iout_Limit_Absolute = Iout_Limit_Relative * OUTPUT_CURRENT_RATED_VALUE * 100.0 / (OUTPUT_CURRENT_RATED_PERCENTAGE_MAX - OUTPUT_CURRENT_RATED_PERCENTAGE_MIN)

                # Echo
                # print(f"Output Current Limit (%): {Iout_Limit_Relative}")
                # print(f"Output Current Limit (IDC): {Iout_Limit_Absolute}")

                # Store Data in Dictionary
                sensors["Output_Current_Limit_Relative"] = Iout_Limit_Relative
                sensors["Output_Current_Limit_Absolute"] = Iout_Limit_Absolute
            case 0x04:
                # Echo
                # print(f"Temp (°C): {val}")

                # Store Data in Dictionary
                sensors["Temperature"] = val
            case 0x05:
                # Echo
                # print(f"Vin (VAC): {val}")

                # Store Data in Dictionary
                sensors["Input_Voltage"] = val

# Set the output voltage to the new value.
# The 'fixed' parameter
#  - if True makes the change permanent ('offline command')
#  - if False the change is temporary (30 seconds per command received, 'online command', repeat at 15 second intervals).
# Voltage between 41.0 and 58.5V - fan will go high below 48V!
def set_voltage(channel, voltage, fixed=False):
    """Set output voltage."""
    validate_range(voltage, OUTPUT_VOLTAGE_MIN, OUTPUT_VOLTAGE_MAX, "Voltage")
    cmd = 0x24 if fixed else 0x21
    send_can_message(channel, [0x03, 0xF0, 0x00, cmd, *float_to_bytearray(voltage)])

    # Echo
    # print(f"Set Output Voltage to {voltage} VDC")

    #if OUTPUT_VOLTAGE_MIN <= voltage <= OUTPUT_VOLTAGE_MAX:
    #    b = float_to_bytearray(voltage)
    #    p = 0x21 if not fixed else 0x24
    #    data = [0x03, 0xF0, 0x00, p, *b]
    #    send_can_message(channel, data)
    #else:
    #    print(f"Voltage should be between {OUTPUT_VOLTAGE_MIN}V and {OUTPUT_VOLTAGE_MAX}V")

# The output current is set in percent to the rated value of the rectifier written in the manual
# Possible values for 'current': 10% - 121% (rated current in the datasheet = 121%)
# The 'fixed' parameter
#  - if True makes the change permanent ('offline command')
#  - if False the change is temporary (30 seconds per command received, 'online command', repeat at 15 second intervals).
def set_current_percentage(channel, percent, fixed=False):
    """Set output current as a percentage."""
    validate_range(percent, OUTPUT_CURRENT_RATED_PERCENTAGE_MIN, OUTPUT_CURRENT_RATED_PERCENTAGE_MAX, "Current percentage")
    cmd = 0x19 if fixed else 0x22

    # Echo
    # print(f"Set Output Current to {percent} %")

    send_can_message(channel, [0x03, 0xF0, 0x00, cmd, *float_to_bytearray(percent / 100.0)])

    #if OUTPUT_CURRENT_RATED_PERCENTAGE_MIN <= current <= OUTPUT_CURRENT_RATED_PERCENTAGE_MAX:
    #    limit = current / 100
    #    b = float_to_bytearray(limit)
    #    p = 0x22 if not fixed else 0x19
    #    data = [0x03, 0xF0, 0x00, p, *b]
    #    send_can_message(channel, data)
    #else:
    #    print(f"Current should be between {OUTPUT_CURRENT_RATED_PERCENTAGE_MIN}% and {OUTPUT_CURRENT_RATED_PERCENTAGE_MAX}%")

# The output current is set as a value
# Possible values for 'current': 5.5A - 62.5A
# The 'fixed' parameter
#  - if True makes the change permanent ('offline command')
#  - if False the change is temporary (30 seconds per command received, 'online command', repeat at 15 second intervals).
def set_current_value(channel, current, fixed=False):
    """Set output current in amps."""
    validate_range(current, OUTPUT_CURRENT_MIN, OUTPUT_CURRENT_MAX, "Current")
    percent = (current / OUTPUT_CURRENT_RATED_VALUE) * OUTPUT_CURRENT_RATED_PERCENTAGE_MAX
    # percent = OUTPUT_CURRENT_RATED_PERCENTAGE_MIN + (current / OUTPUT_CURRENT_RATED_VALUE) * (OUTPUT_CURRENT_RATED_PERCENTAGE_MAX - OUTPUT_CURRENT_RATED_PERCENTAGE_MIN)

    # Echo
    # print(f"Set Output Current to {current} ADC / {percent} %")

    set_current_percentage(channel, percent, fixed)

    #if OUTPUT_CURRENT_MIN <= current <= OUTPUT_CURRENT_MAX:
    #    # 62.5A is the nominal current of Emerson/Vertiv R48-3000e and corresponds to 121%
    #    percentage = (current/OUTPUT_CURRENT_RATED_VALUE)*OUTPUT_CURRENT_RATED_PERCENTAGE
    #    set_current_percentage(channel , percentage, fixed)
    #else:
    #    print(f"Current should be between {OUTPUT_CURRENT_MIN}A and {OUTPUT_CURRENT_MAX}A")

# Time to ramp up the rectifiers output voltage to the set voltage value, and enable/disable
def walk_in(channel, time=0, enable=False):
    if not enable:
        data = [0x03, 0xF0, 0x00, 0x32, 0x00, 0x00, 0x00, 0x00]
    else:
        data = [0x03, 0xF0, 0x00, 0x32, 0x00, 0x01, 0x00, 0x00]
        b = float_to_bytearray(time)
        data.extend(b)
    send_can_message(channel, data)

# AC input current limit (called Diesel power limit): gives the possibility to reduce the overall power of the rectifier
def limit_input(channel, current):
    b = float_to_bytearray(current)
    data = [0x03, 0xF0, 0x00, 0x1A, *b]
    send_can_message(channel, data)

# Restart after overvoltage enable/disable
def restart_overvoltage(channel, state=False):
    if not state:
        data = [0x03, 0xF0, 0x00, 0x39, 0x00, 0x00, 0x00, 0x00]
    else:
        data = [0x03, 0xF0, 0x00, 0x39, 0x00, 0x01, 0x00, 0x00]
    send_can_message(channel, data)


# Execution as a Script
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Set/Get Parameters from Emerson/Vertiv Rectifiers.')

    parser.add_argument('-m', '--mode',
                        default="none",
                        help='Mode of Operation (set/get)'
                        )

    parser.add_argument('-v', '--voltage',
                        type=float,
                        help='Voltage Set Point of the Charger (41.0VDC - 58.5VDV)'
                        )

    parser.add_argument('-cv', '--current_value',
                        type=float,
                        help='Current Set Point of the Charger (5.5ADC - 62.5ADC)'
                        )

    parser.add_argument('-cp', '--current_percent',
                        type=float,
                        help='Current Set Point of the Charger in percent (10% - 121%)'
                        )

    parser.add_argument('-p',
                        '--permanent',
                        action='store_true',
                        help='Make settings permanent'
                        )

    parser.add_argument('-I', '--interface',
                        default="can0",
                        help='Adapter Interface (can0, can1, ...)'
                        )

    parser.add_argument('-C', '--configure',
                        action='store_true',
                        help='Configure link (bitrate, bring up interface) as well'
                        )

    parser.add_argument("--walk_in",
                        type=str_to_bool,
                        help="Enable or disable walk-in"
                        )

    parser.add_argument("--walk_in_time",
                        type=float,
                        help="Walk-in ramp-up time (seconds)"
                        )

    parser.add_argument("--limit_input",
                        type=float,
                        help="Set AC input current limit (amps)"
                        )

    parser.add_argument("--restart_overvoltage",
                        type=str_to_bool,
                        help="Enable or disable restart after overvoltage"
                        )

    args = parser.parse_args()

    if args.configure == True:
        config(args.interface)

    if args.mode == "set":
        # Debug
        # print(f"{args.permanent}")

        if args.voltage is not None:
            set_voltage(args.interface , args.voltage , args.permanent)
        if args.current_value is not None:
            set_current_value(args.interface , args.current_value , args.permanent)
        if args.current_percent is not None:
            set_current_percentage(args.interface , args.current_percent , args.permanent)
        if args.walk_in is not None:
            walk_in(args.interface, time=args.walk_in_time or 0, enable=args.walk_in)
        if args.limit_input:
            limit_input(args.interface, args.limit_input)
        if args.restart_overvoltage is not None:
            restart_overvoltage(args.interface, state=args.restart_overvoltage)
    elif args.mode== "get":
        receive_can_message(args.interface)

    #config('can0')
    #set_voltage('can0', 52.0, False)
    #set_current('can0', 10.0, False)
    #walk_in('can0', False)
    #limit_input('can0', 10.0)
    #restart_overvoltage('can0', False)
