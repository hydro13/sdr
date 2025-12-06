#!/usr/bin/env python3
"""
Extract ALL Read results for gateway_service.py from JSONL
The LAST read should be the most complete TANK version!
"""

import json
from pathlib import Path

JSONL_PATH = r"C:\Users\stati\.claude\projects\D--AI-DEV-TotalRecallV4-TotalRecallv4-repo\0a98d0c5-ba93-4132-bee0-a154f2718184.jsonl"
OUTPUT_DIR = Path(__file__).parent / "gateway_reads"

OUTPUT_DIR.mkdir(exist_ok=True)

print("=" * 80)
print("EXTRACTING ALL gateway_service.py READS FROM JSONL")
print("=" * 80)
print()

# Track all Reads
reads = []

with open(JSONL_PATH, 'r', encoding='utf-8') as f:
    for line_num, line in enumerate(f, 1):
        if not line.strip():
            continue

        try:
            entry = json.loads(line)

            # Find Read commands
            if 'message' in entry and 'content' in entry['message']:
                content = entry['message']['content']
                if isinstance(content, list):
                    for block in content:
                        if block.get('type') == 'tool_use' and block.get('name') == 'Read':
                            file_path = block.get('input', {}).get('file_path', '')
                            if 'gateway_service.py' in file_path:
                                reads.append({
                                    'line': line_num,
                                    'tool_id': block.get('id'),
                                    'file_path': file_path
                                })

            # Find tool_results
            if 'message' in entry and 'content' in entry['message']:
                content = entry['message']['content']
                if isinstance(content, list):
                    for block in content:
                        if block.get('type') == 'tool_result':
                            tool_use_id = block.get('tool_use_id')

                            # Match with Read
                            matching_read = None
                            for read_op in reads:
                                if read_op['tool_id'] == tool_use_id:
                                    matching_read = read_op
                                    break

                            if matching_read and 'content_saved' not in matching_read:
                                # Extract content
                                result_content = block.get('content', '')

                                if isinstance(result_content, list):
                                    full_text = ''
                                    for item in result_content:
                                        if isinstance(item, dict) and item.get('type') == 'text':
                                            full_text += item.get('text', '')
                                        elif isinstance(item, str):
                                            full_text += item
                                    result_content = full_text

                                if result_content and len(result_content) > 1000:
                                    # Save this Read result
                                    read_num = reads.index(matching_read) + 1
                                    output_file = OUTPUT_DIR / f"read_{read_num:02d}_line_{line_num:05d}.py"

                                    with open(output_file, 'w', encoding='utf-8') as out:
                                        out.write(result_content)

                                    matching_read['content_saved'] = True
                                    matching_read['size'] = len(result_content)
                                    matching_read['result_line'] = line_num
                                    matching_read['output_file'] = output_file

                                    print(f"Read #{read_num:2d} (cmd line {matching_read['line']:5d}, result line {line_num:5d})")
                                    print(f"  Size: {len(result_content):7d} chars")
                                    print(f"  Saved: {output_file.name}")
                                    print()

        except:
            pass

print("=" * 80)
print(f"EXTRACTED {len([r for r in reads if 'content_saved' in r])} READ RESULTS")
print("=" * 80)
print()

# Find largest (most complete)
reads_with_content = [r for r in reads if 'content_saved' in r]
if reads_with_content:
    largest = max(reads_with_content, key=lambda r: r['size'])
    read_num = reads.index(largest) + 1

    print("LARGEST (most complete) version:")
    print(f"  Read #{read_num}")
    print(f"  Command line: {largest['line']}")
    print(f"  Result line: {largest['result_line']}")
    print(f"  Size: {largest['size']} chars")
    print(f"  File: {largest['output_file']}")
    print()
    print("This is likely the FINAL TANK Edition version!")
    print()
    print("Use this file:")
    print(f"  cp {largest['output_file']} ../sdr-gateway/src/gateway_service.py")
