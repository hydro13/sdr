#!/usr/bin/env python3
"""
Find gateway_service.py base content from JSONL

Strategy: The TANK session READ gateway_service.py before editing it.
That Read result is in the JSONL tool_result entries!

Date: 2025-11-23
"""

import json
from pathlib import Path

JSONL_PATH = r"C:\Users\stati\.claude\projects\D--AI-DEV-TotalRecallV4-TotalRecallv4-repo\0a98d0c5-ba93-4132-bee0-a154f2718184.jsonl"
OUTPUT_FILE = Path(__file__).parent / "gateway_service_BASE_FROM_JSONL.py"

print("=" * 80)
print("SEARCHING FOR gateway_service.py BASE VERSION IN JSONL")
print("=" * 80)
print()

# Track when we find Read operations
read_operations = []
edit_operations = []

with open(JSONL_PATH, 'r', encoding='utf-8') as f:
    for line_num, line in enumerate(f, 1):
        if not line.strip():
            continue

        try:
            entry = json.loads(line)

            # Check for Read tool_use
            if 'message' in entry and 'content' in entry['message']:
                content = entry['message']['content']
                if isinstance(content, list):
                    for block in content:
                        # Looking for Read commands
                        if block.get('type') == 'tool_use' and block.get('name') == 'Read':
                            file_path = block.get('input', {}).get('file_path', '')
                            if 'gateway_service.py' in file_path:
                                read_operations.append({
                                    'line': line_num,
                                    'tool_id': block.get('id'),
                                    'file_path': file_path
                                })
                                print(f"Found Read command at line {line_num}: {file_path}")

                        # Track Edit operations too (to know when edits start)
                        if block.get('type') == 'tool_use' and block.get('name') == 'Edit':
                            file_path = block.get('input', {}).get('file_path', '')
                            if 'gateway_service.py' in file_path:
                                edit_operations.append({
                                    'line': line_num,
                                    'file_path': file_path
                                })

            # Check for tool_result (contains Read output!)
            if 'message' in entry and 'content' in entry['message']:
                content = entry['message']['content']
                if isinstance(content, list):
                    for block in content:
                        if block.get('type') == 'tool_result':
                            tool_use_id = block.get('tool_use_id')

                            # Check if this is a result for one of our Read operations
                            matching_read = None
                            for read_op in read_operations:
                                if read_op['tool_id'] == tool_use_id:
                                    matching_read = read_op
                                    break

                            if matching_read:
                                # Extract content from tool_result
                                result_content = block.get('content', '')

                                # tool_result content can be string or list
                                if isinstance(result_content, list):
                                    # Join all text blocks
                                    full_text = ''
                                    for item in result_content:
                                        if isinstance(item, dict) and item.get('type') == 'text':
                                            full_text += item.get('text', '')
                                        elif isinstance(item, str):
                                            full_text += item
                                    result_content = full_text

                                if result_content and len(result_content) > 1000:  # Substantial content
                                    print(f"\nFound Read RESULT at line {line_num}")
                                    print(f"  Content size: {len(result_content)} chars")
                                    print(f"  For Read at line: {matching_read['line']}")

                                    # Check if this is BEFORE the first Edit
                                    first_edit_line = edit_operations[0]['line'] if edit_operations else 999999
                                    if line_num < first_edit_line:
                                        print(f"  OK This Read is BEFORE first Edit (line {first_edit_line})")
                                        print(f"  OK This is the BASE version!")

                                        # Save it
                                        with open(OUTPUT_FILE, 'w', encoding='utf-8') as out:
                                            out.write(result_content)

                                        print()
                                        print("=" * 80)
                                        print("SUCCESS - BASE VERSION FOUND AND SAVED")
                                        print("=" * 80)
                                        print(f"File: {OUTPUT_FILE}")
                                        print(f"Size: {len(result_content)} chars")
                                        print()
                                        print("Now run reconstruct_gateway_from_base.py to apply edits!")
                                        exit(0)
                                    else:
                                        print(f"  X This Read is AFTER first Edit - not the base")

        except json.JSONDecodeError:
            continue

print()
print("=" * 80)
print("WARNING - No base version found!")
print("=" * 80)
print("This might mean the TANK session started with edits directly.")
