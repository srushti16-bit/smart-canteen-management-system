from pathlib import Path
text = Path('tmp_js.js').read_text(encoding='utf-8')
level = 0
in_single = False
in_double = False
in_back = False
escaped = False
for c in text:
    if escaped:
        escaped = False
        continue
    if c == '\\':
        escaped = True
        continue
    if in_single:
        if c == "'":
            in_single = False
        continue
    if in_double:
        if c == '"':
            in_double = False
        continue
    if in_back:
        if c == '`':
            in_back = False
        continue
    if c == "'":
        in_single = True
        continue
    if c == '"':
        in_double = True
        continue
    if c == '`':
        in_back = True
        continue
    if c == '{':
        level += 1
    elif c == '}':
        level -= 1

print('final level', level)

level = 0
lineno = 1
for line in text.splitlines():
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '\\':
            i += 2
            continue
        if ch == '{':
            level += 1
        elif ch == '}':
            level -= 1
        i += 1
    if lineno % 20 == 0 or lineno > 700:
        print('line', lineno, 'level', level)
    if level < 0:
        print('negative at line', lineno)
        break
    lineno += 1
print('line end level', level)
