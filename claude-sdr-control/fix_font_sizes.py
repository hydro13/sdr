#!/usr/bin/env python3
"""
Fix all hardcoded font-sizes in unified-styles.css to be relative to --font-size-base
"""
import re

# Font size mappings (px → ratio relative to 13px base)
FONT_SIZE_RATIOS = {
    '10px': '0.77',
    '11px': '0.85',
    '12px': '0.92',
    '13px': '1.0',
    '14px': '1.08',
    '16px': '1.23',
    '18px': '1.38',
    '20px': '1.54',
    '24px': '1.85',
    '32px': '2.46',
    '36px': '2.77',
}

def fix_font_sizes(css_path):
    """Replace all hardcoded font-sizes with calc() expressions"""
    with open(css_path, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    replacements = 0

    # Replace each hardcoded font-size
    for px_value, ratio in FONT_SIZE_RATIOS.items():
        # Match: font-size: XXpx; but NOT if already has calc() or var()
        pattern = rf'font-size:\s*{re.escape(px_value)};(?!\s*/\*)'

        def replacement(match):
            nonlocal replacements
            replacements += 1
            return f'font-size: calc(var(--font-size-base) * {ratio}); /* {px_value} at default 13px */'

        content = re.sub(pattern, replacement, content)

    # Write back
    if content != original_content:
        with open(css_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f'✅ Fixed {replacements} hardcoded font-sizes')
        return replacements
    else:
        print('⚠️ No changes made')
        return 0

if __name__ == '__main__':
    css_file = 'static/unified-styles.css'
    count = fix_font_sizes(css_file)
    print(f'\nTotal replacements: {count}')
