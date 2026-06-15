#!/usr/bin/env python3
"""
Script to remove markPaid function from order_detail.html
"""

file_path = r'e:\last lasdy\ur resturant\RESTURANT\WAITERAPP\app\templates\order_detail.html'

# Read the file
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Find and remove the markPaid function
# Pattern to match: from "async function markPaid()" to its closing "}"
import re

# Find the function
pattern = r'\s*async function markPaid\(\) \{[^}]*\{[^}]*\}[^}]*\}\s*\n'
content_new = re.sub(pattern, '\n', content, flags=re.DOTALL)

# If the regex didn't work, try line-by-line approach
if 'async function markPaid' in content_new:
    lines = content.split('\n')
    new_lines = []
    skip = False
    brace_count = 0
    
    for line in lines:
        if 'async function markPaid' in line:
            skip = True
            brace_count = 0
        
        if skip:
            brace_count += line.count('{') - line.count('}')
            if brace_count <= 0 and '}' in line:
                skip = False
                continue
        
        if not skip:
            new_lines.append(line)
    
    content_new = '\n'.join(new_lines)

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content_new)

print("✓ Removed markPaid function from order_detail.html")
