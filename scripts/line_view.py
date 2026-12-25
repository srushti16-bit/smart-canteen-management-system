from pathlib import Path
for i, line in enumerate(Path('tmp_js.js').read_text(encoding='utf-8').splitlines(), 1):
    if 740 <= i <= 770:
        print(f'{i:04d}: {line}')
