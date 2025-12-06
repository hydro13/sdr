#!/usr/bin/env python3
"""
TANK Edition Recovery - gateway_service.py Reconstructor

Reads operations_log.json and applies ALL Edit operations to gateway_service.py
in chronological order to reconstruct TANK Edition version.

Date: 2025-11-23
Purpose: Recover TANK Edition gateway_service.py from JSONL logs
"""

import json
import os
from pathlib import Path

# Paths
RECOVERY_DIR = Path(__file__).parent
OPERATIONS_LOG = RECOVERY_DIR / "operations_log.json"
CURRENT_GATEWAY = r"D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\claude-sdr-control\sdr-gateway\src\gateway_service.py"
OUTPUT_FILE = RECOVERY_DIR / "gateway_service.py.RECOVERED"

print("=" * 80)
print("TANK EDITION RECOVERY - gateway_service.py")
print("=" * 80)
print()

# Load operations log
print(f"Loading operations log: {OPERATIONS_LOG}")
with open(OPERATIONS_LOG, 'r', encoding='utf-8') as f:
    all_operations = json.load(f)

# Extract gateway_service.py operations
gateway_path = r"D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\claude-sdr-control\sdr-gateway\src\gateway_service.py"
gateway_ops = all_operations.get(gateway_path, [])

print(f"Found {len(gateway_ops)} operations for gateway_service.py")
print()

if len(gateway_ops) == 0:
    print("ERROR: No operations found for gateway_service.py!")
    exit(1)

# Read current (broken) version as starting point
print(f"Reading base file: {CURRENT_GATEWAY}")
with open(CURRENT_GATEWAY, 'r', encoding='utf-8') as f:
    content = f.read()
print(f"  Current file size: {len(content)} bytes")
print()

# Apply all edits in chronological order
print("Applying TANK Edition edits:")
print("-" * 80)

edit_count = 0
for i, op in enumerate(gateway_ops, 1):
    if op['type'] == 'Edit':
        old_string = op['old_string']
        new_string = op['new_string']
        op_num = op['op_num']
        line_num = op['line']

        # Check if old_string exists in content
        if old_string not in content:
            print(f"[{i:2d}] Op {op_num:3d} (line {line_num:5d}): SKIP - old_string not found")
            # Show first 100 chars of old_string for debugging
            preview = old_string[:100].replace('\n', '\\n')
            print(f"     Looking for: {preview}...")
            continue

        # Apply edit
        content = content.replace(old_string, new_string, 1)  # Replace only first occurrence
        edit_count += 1

        # Show progress
        old_preview = old_string[:60].replace('\n', '\\n')
        new_preview = new_string[:60].replace('\n', '\\n')
        print(f"[{i:2d}] Op {op_num:3d} (line {line_num:5d}): OK APPLIED")
        print(f"     Old: {old_preview}...")
        print(f"     New: {new_preview}...")
        print()

print("-" * 80)
print(f"Applied {edit_count}/{len(gateway_ops)} edits successfully")
print()

# Write recovered version
print(f"Writing recovered version: {OUTPUT_FILE}")
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write(content)
print(f"  Recovered file size: {len(content)} bytes")
print()

print("=" * 80)
print("RECOVERY COMPLETE")
print("=" * 80)
print()
print("NEXT STEPS:")
print("1. Review the recovered file:")
print(f"   {OUTPUT_FILE}")
print("2. If it looks correct, copy to gateway location:")
print(f"   {CURRENT_GATEWAY}")
print("3. Test with: python sdr_web_server.py")
print()
