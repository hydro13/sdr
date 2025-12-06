#!/usr/bin/env python3
"""
TANK Edition Recovery - Reconstruct ALL files

Reconstructs all TANK Edition files from operations_log.json
Files with Write operations get full reconstruction.
Files with only Edits need manual handling.

Date: 2025-11-23
"""

import json
import os
from pathlib import Path

# Paths
RECOVERY_DIR = Path(__file__).parent
OPERATIONS_LOG = RECOVERY_DIR / "operations_log.json"
FILES_DIR = RECOVERY_DIR / "recovered-files"

# Create output directory
FILES_DIR.mkdir(exist_ok=True)

print("=" * 80)
print("TANK EDITION FULL RECOVERY")
print("=" * 80)
print()

# Load operations log
print(f"Loading: {OPERATIONS_LOG}")
with open(OPERATIONS_LOG, 'r', encoding='utf-8') as f:
    all_operations = json.load(f)

print(f"Files in log: {len(all_operations)}")
print()

# Reconstruct each file
for file_path, operations in all_operations.items():
    filename = Path(file_path).name
    output_path = FILES_DIR / filename

    print(f"\n{'=' * 80}")
    print(f"File: {filename}")
    print(f"  Operations: {len(operations)}")

    # Check operation types
    op_types = [op['type'] for op in operations]
    has_write = 'Write' in op_types
    has_edit = 'Edit' in op_types

    print(f"  Write: {has_write}, Edits: {op_types.count('Edit')}")

    if not has_write:
        print(f"  Status: SKIP - No Write operation (needs base file)")
        continue

    # Start with first Write operation
    write_ops = [op for op in operations if op['type'] == 'Write']
    if len(write_ops) > 1:
        print(f"  WARNING: Multiple Write operations ({len(write_ops)}) - using first")

    # Get initial content from first Write
    content = write_ops[0]['content']
    print(f"  Initial size: {len(content)} bytes (from Write op #{write_ops[0]['op_num']})")

    # Apply all Edit operations in chronological order
    edit_count = 0
    skip_count = 0

    for op in operations:
        if op['type'] == 'Edit':
            old_string = op['old_string']
            new_string = op['new_string']

            if old_string in content:
                content = content.replace(old_string, new_string, 1)
                edit_count += 1
            else:
                skip_count += 1
                # Don't print for every skip, just count

    print(f"  Edits: {edit_count} applied, {skip_count} skipped")
    print(f"  Final size: {len(content)} bytes")

    # Write reconstructed file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f"  Saved: {output_path}")

print()
print("=" * 80)
print("RECOVERY COMPLETE")
print("=" * 80)
print()
print(f"Recovered files location: {FILES_DIR}")
print()
print("Files with Write operations have been reconstructed.")
print("Files with only Edits (like gateway_service.py) need manual recovery.")
