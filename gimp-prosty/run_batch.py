"""Run a Python script inside a disposable GIMP profile: python run_batch.py smoke_test.py"""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
TEST_PROFILE = ROOT / 'test-profile'


def main():
    spec = importlib.util.spec_from_file_location('gimp_prosty_profile', ROOT / 'profile.py')
    gp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gp)
    bin_dir = gp.find_gimp_bin()
    if bin_dir is None:
        sys.exit('Nie znaleziono GIMP 3 (ustaw GIMP_PROSTY_BIN).')
    # Always test the current plug-in source, never a stale copy.
    target = TEST_PROFILE / 'plug-ins' / 'gimp-prosty'
    target.mkdir(parents=True, exist_ok=True)
    for source in (ROOT / 'gimp-prosty').glob('*.py'):
        shutil.copy2(source, target / source.name)
    (target / 'gimp-prosty.json').unlink(missing_ok=True)  # left by an earlier test version
    script = str(Path(sys.argv[1]).resolve()).replace('\\', '/')
    command = f"exec(compile(open({script!r}, encoding='utf-8').read(), {script!r}, 'exec'))"
    args = [str(bin_dir / 'gimp-console-3.exe'), '--new-instance', '--no-data', '--no-splash',
            '--quit', '--batch-interpreter=python-fu-eval', '-b', command]
    env = dict(os.environ, GIMP3_DIRECTORY=str(TEST_PROFILE), GIMP_PROSTY_ROOT=str(ROOT),
               LANGUAGE='pl', LANG='pl_PL.UTF-8')
    result = subprocess.run(args, env=env, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=300)
    print(result.stdout)
    print(result.stderr)
    sys.exit(result.returncode)


if __name__ == '__main__':
    main()
