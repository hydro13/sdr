#!/usr/bin/env python3
"""
Most basic serial test - just open and read
"""
import serial
import time

print("Opening COM3...")
ser = serial.Serial('COM3', baudrate=115200, timeout=1)
print("Opened!")

print("\nSending 'help' command...")
ser.write(b'help\n')
ser.flush()

print("Waiting 1 second...")
time.sleep(1)

print(f"Bytes waiting: {ser.in_waiting}")

if ser.in_waiting > 0:
    data = ser.read(ser.in_waiting)
    print(f"Raw data: {repr(data)}")
    print(f"Decoded: {data.decode('utf-8', errors='ignore')}")
else:
    print("No data received!")

print("\n--- Testing different baudrates ---")
ser.close()

for baudrate in [9600, 19200, 38400, 57600, 115200]:
    print(f"\nTrying baudrate: {baudrate}")
    try:
        ser = serial.Serial('COM3', baudrate=baudrate, timeout=0.5)
        ser.write(b'help\n')
        ser.flush()
        time.sleep(0.5)

        if ser.in_waiting > 0:
            data = ser.read(ser.in_waiting)
            print(f"  SUCCESS! Got {len(data)} bytes: {repr(data[:50])}")
        else:
            print(f"  No response")
        ser.close()
    except Exception as e:
        print(f"  Error: {e}")

print("\nDone!")
