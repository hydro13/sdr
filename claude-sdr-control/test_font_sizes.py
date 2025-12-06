#!/usr/bin/env python3
"""
Test that all font-sizes in unified-styles.css are relative to --font-size-base
"""
import re
import sys

def test_font_sizes(css_path):
    """Verify all font-sizes use calc(var(--font-size-base) * ratio)"""
    with open(css_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Find all font-size declarations
    font_size_pattern = r'font-size:\s*([^;]+);'
    matches = re.findall(font_size_pattern, content)

    print(f"Found {len(matches)} font-size declarations\n")

    hardcoded_px = []
    calc_expressions = []

    for match in matches:
        match = match.strip()
        if 'calc(var(--font-size-base)' in match:
            calc_expressions.append(match)
        elif match.endswith('px'):
            hardcoded_px.append(match)

    # Results
    print(f"[OK] Relative font-sizes (calc): {len(calc_expressions)}")
    print(f"[!!] Hardcoded font-sizes (px): {len(hardcoded_px)}")

    if hardcoded_px:
        print("\n[FAILED] Found hardcoded px values:")
        for px in hardcoded_px:
            print(f"   - {px}")
        return False

    # Verify calc expressions are valid
    print("\nChecking calc() expressions:")
    invalid_calcs = []

    calc_pattern = r'calc\(var\(--font-size-base\)\s*\*\s*([\d.]+)\)'
    for expr in calc_expressions:
        match = re.search(calc_pattern, expr)
        if match:
            ratio = float(match.group(1))
            print(f"   [OK] {expr[:60]}... (ratio: {ratio})")
        else:
            print(f"   [FAIL] Invalid: {expr}")
            invalid_calcs.append(expr)

    if invalid_calcs:
        print("\n[FAILED] Invalid calc() expressions found!")
        return False

    print("\n[SUCCESS] ALL TESTS PASSED!")
    print(f"   - {len(calc_expressions)} font-sizes use relative calc()")
    print(f"   - 0 hardcoded px values")
    print(f"   - All calc() expressions are valid")
    return True

if __name__ == '__main__':
    css_file = 'static/unified-styles.css'
    success = test_font_sizes(css_file)
    sys.exit(0 if success else 1)
