#!/usr/bin/env python3
"""
TANK Edition Recovery Script
Extracts all Write/Edit commands from JSONL session file
CRITICAL: This script is READ-ONLY for JSONL files!

Date: 2025-11-23
Purpose: Recover lost TANK Edition code from session logs
"""

import json
import os
from pathlib import Path
from collections import defaultdict

# JSONL source (READ-ONLY!)
JSONL_PATH = r"C:\Users\stati\.claude\projects\D--AI-DEV-TotalRecallV4-TotalRecallv4-repo\0a98d0c5-ba93-4132-bee0-a154f2718184.jsonl"

# Recovery directory (where we WRITE reconstructed files)
RECOVERY_DIR = Path(__file__).parent

# Track all file operations in chronological order
file_operations = defaultdict(list)
operation_count = 0

print("=" * 80)
print("TANK EDITION RECOVERY - JSONL EXTRACTION")
print("=" * 80)
print(f"Source: {JSONL_PATH}")
print(f"Target: {RECOVERY_DIR}")
print()

# Read JSONL line by line (READ-ONLY!)
with open(JSONL_PATH, 'r', encoding='utf-8') as f:
    for line_num, line in enumerate(f, 1):
        if not line.strip():
            continue

        try:
            entry = json.loads(line)

            # Check for tool_use in message.content
            if 'message' in entry and 'content' in entry['message']:
                content = entry['message']['content']
                if isinstance(content, list):
                    for content_block in content:
                        if content_block.get('type') == 'tool_use':
                            tool_name = content_block.get('name')
                            tool_input = content_block.get('input', {})

                            if tool_name == 'Write':
                                file_path = tool_input.get('file_path')
                                file_content = tool_input.get('content')

                                if file_path and file_content is not None:
                                    operation_count += 1
                                    file_operations[file_path].append({
                                        'type': 'Write',
                                        'line': line_num,
                                        'op_num': operation_count,
                                        'content': file_content
                                    })
                                    print(f"[{operation_count:4d}] Line {line_num:6d}: Write -> {file_path}")

                            elif tool_name == 'Edit':
                                file_path = tool_input.get('file_path')
                                old_string = tool_input.get('old_string')
                                new_string = tool_input.get('new_string')

                                if file_path and old_string is not None and new_string is not None:
                                    operation_count += 1
                                    file_operations[file_path].append({
                                        'type': 'Edit',
                                        'line': line_num,
                                        'op_num': operation_count,
                                        'old_string': old_string,
                                        'new_string': new_string
                                    })
                                    print(f"[{operation_count:4d}] Line {line_num:6d}: Edit  -> {file_path}")

        except json.JSONDecodeError as e:
            print(f"Warning: Skipping malformed line {line_num}: {e}")
            continue

print()
print("=" * 80)
print(f"EXTRACTION COMPLETE: {operation_count} operations found")
print(f"Files affected: {len(file_operations)}")
print("=" * 80)
print()

# Show summary
print("FILES TO RECONSTRUCT:")
print("-" * 80)
for file_path in sorted(file_operations.keys()):
    ops = file_operations[file_path]
    print(f"  {file_path}")
    print(f"    Operations: {len(ops)} ({'->'.join(op['type'][0] for op in ops)})")
print()

# Save operations log
log_path = RECOVERY_DIR / "operations_log.json"
with open(log_path, 'w', encoding='utf-8') as f:
    json.dump(dict(file_operations), f, indent=2)
print(f"Operations log saved: {log_path}")
print()

print("=" * 80)
print("NEXT STEP: Review operations_log.json before reconstruction")
print("=" * 80)
