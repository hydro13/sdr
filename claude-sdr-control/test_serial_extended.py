#!/usr/bin/env python3
"""
Extended serial test - read more data, wait longer
"""
import serial
import time

print("Opening COM3 at 115200 baud...")
ser = serial.Serial('COM3', baudrate=115200, timeout=0.5)
print("Opened!\n")

# Clear any pending data
ser.reset_input_buffer()

print("=" * 60)
print("Sending 'help' command...")
print("=" * 60)
ser.write(b'help\n')
ser.flush()

print("Reading response for 3 seconds...")
all_data = b''
start = time.time()

while time.time() - start < 3.0:
    if ser.in_waiting > 0:
        chunk = ser.read(ser.in_waiting)
        all_data += chunk
        print(f"[{time.time()-start:.2f}s] Got {len(chunk)} bytes: {repr(chunk)}")
    time.sleep(0.05)

print("\n" + "=" * 60)
print("Total response:")
print("=" * 60)
print(f"Raw: {repr(all_data)}")
print(f"\nDecoded:\n{all_data.decode('utf-8', errors='ignore')}")
print("=" * 60)

# Try applist too
print("\n\n" + "=" * 60)
print("Sending 'applist' command...")
print("=" * 60)
ser.reset_input_buffer()
ser.write(b'applist\n')
ser.flush()

print("Reading response for 3 seconds...")
all_data = b''
start = time.time()

while time.time() - start < 3.0:
    if ser.in_waiting > 0:
        chunk = ser.read(ser.in_waiting)
        all_data += chunk
        print(f"[{time.time()-start:.2f}s] Got {len(chunk)} bytes: {repr(chunk)}")
    time.sleep(0.05)

print("\n" + "=" * 60)
print("Total response:")
print("=" * 60)
print(f"Raw: {repr(all_data)}")
print(f"\nDecoded:\n{all_data.decode('utf-8', errors='ignore')}")
print("=" * 60)

ser.close()
print("\nDone!")
