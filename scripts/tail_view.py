from pathlib import Path
lines = Path('tmp_js.js').read_text(encoding='utf-8').splitlines()
for i, l in enumerate(lines[-30:], len(lines)-29):
    print(i, repr(l))
