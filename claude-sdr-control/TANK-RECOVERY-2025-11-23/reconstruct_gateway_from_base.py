#!/usr/bin/env python3
"""
Reconstruct TANK Edition gateway_service.py

Uses base version from JSONL + applies all 24 edits

Date: 2025-11-23
"""

import json
from pathlib import Path

BASE_FILE = Path(__file__).parent / "gateway_service_BASE_FROM_JSONL.py"
OPERATIONS_LOG = Path(__file__).parent / "operations_log.json"
OUTPUT_FILE = Path(__file__).parent / "gateway_service_TANK_EDITION.py"

print("=" * 80)
print("TANK EDITION RECONSTRUCTION - gateway_service.py")
print("=" * 80)
print()

# Load base version
print(f"Loading base: {BASE_FILE}")
with open(BASE_FILE, 'r', encoding='utf-8') as f:
    content = f.read()
print(f"  Base size: {len(content)} chars")
print()

# Load operations
print(f"Loading operations: {OPERATIONS_LOG}")
with open(OPERATIONS_LOG, 'r', encoding='utf-8') as f:
    all_operations = json.load(f)

# Get gateway_service.py operations
gateway_path = r"D:\AI-DEV\TotalRecallV4\TotalRecallv4-repo\dev\SDR\claude-sdr-control\sdr-gateway\src\gateway_service.py"
gateway_ops = all_operations.get(gateway_path, [])
print(f"  Operations: {len(gateway_ops)}")
print()

# Apply all edits in chronological order
print("Applying TANK Edition edits:")
print("-" * 80)

applied = 0
skipped = 0
failed_ops = []

for i, op in enumerate(gateway_ops, 1):
    if op['type'] != 'Edit':
        continue

    old_string = op['old_string']
    new_string = op['new_string']
    op_num = op['op_num']
    line_num = op['line']

    # Try to apply
    if old_string in content:
        content = content.replace(old_string, new_string, 1)
        applied += 1
        print(f"[{i:2d}] Op {op_num:3d}: OK")
    else:
        skipped += 1
        failed_ops.append({
            'op_num': op_num,
            'line': line_num,
            'preview': old_string[:100].replace('\n', '\\n')
        })
        print(f"[{i:2d}] Op {op_num:3d}: SKIP (not found)")

print("-" * 80)
print(f"Applied: {applied}/{len(gateway_ops)}")
print(f"Skipped: {skipped}")
print()

# Write result
print(f"Writing: {OUTPUT_FILE}")
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write(content)
print(f"  Final size: {len(content)} chars")
print()

if skipped > 0:
    print("=" * 80)
    print(f"WARNING: {skipped} edits could not be applied")
    print("=" * 80)
    print()
    print("Failed operations:")
    for fail in failed_ops:
        print(f"  Op {fail['op_num']:3d} (line {fail['line']}): {fail['preview']}...")
    print()
    print("This might be OK if those edits were already in the base version,")
    print("or if they were reverted/refined in later edits.")
else:
    print("=" * 80)
    print("PERFECT RECONSTRUCTION - ALL EDITS APPLIED")
    print("=" * 80)

print()
print("=" * 80)
print("NEXT STEPS:")
print("=" * 80)
print("1. Review the reconstructed file:")
print(f"   {OUTPUT_FILE}")
print("2. Compare with current version to verify changes")
print("3. Copy to gateway location if correct:")
print(f"   dev/SDR/claude-sdr-control/sdr-gateway/src/gateway_service.py")
print("4. Test with: python sdr_web_server.py")
