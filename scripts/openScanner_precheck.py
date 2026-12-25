from pathlib import Path
for i, line in enumerate(Path('tmp_js.js').read_text(encoding='utf-8').splitlines(),1):
    if 640 <= i <= 684:
        print(f'{i:04d}: {line}')
