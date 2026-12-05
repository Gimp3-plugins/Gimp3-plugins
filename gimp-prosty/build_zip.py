"""Build GIMP-Prosty.zip from the current sources: python build_zip.py"""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
PLUGIN = tuple(sorted(f'gimp-prosty/{p.name}' for p in (ROOT / 'gimp-prosty').glob('*.py')))
FILES = PLUGIN + ('profile.py', 'launch.py', 'README.md', 'README.en.md', 'docs/screenshot.png',
                  'Uruchom GIMP Prosty.vbs', 'Zainstaluj prosty interfejs.cmd', 'Przywróć poprzedni interfejs.cmd')


def main():
    target = ROOT / 'GIMP-Prosty.zip'
    tmp = target.with_suffix('.zip.tmp')
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, name)  # non-ASCII names get the UTF-8 flag automatically
    tmp.replace(target)
    with zipfile.ZipFile(target) as archive:
        for name in FILES:
            assert archive.read(name) == (ROOT / name).read_bytes(), name
    print(f'{target.name}: {len(FILES)} plików, {target.stat().st_size} B')


if __name__ == '__main__':
    main()
