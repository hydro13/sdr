#!/usr/bin/env python3
"""
Test different line endings
"""
import serial
import time

ser = serial.Serial('COM3', baudrate=115200, timeout=0.5)

line_endings = {
    'LF (\\n)': b'\n',
    'CR (\\r)': b'\r',
    'CRLF (\\r\\n)': b'\r\n',
}

for name, ending in line_endings.items():
    print(f"\n{'='*60}")
    print(f"Testing with {name}")
    print('='*60)

    ser.reset_input_buffer()
    ser.write(b'help' + ending)
    ser.flush()

    time.sleep(1.0)

    if ser.in_waiting > 0:
        data = ser.read(ser.in_waiting)
        print(f"Response: {repr(data)}")
        if len(data) > 10:
            print(f"Decoded:\n{data.decode('utf-8', errors='ignore')}")
    else:
        print("No response!")

ser.close()
print("\nDone!")
