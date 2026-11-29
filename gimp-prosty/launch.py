"""Start GIMP together with the GIMP Prosty panel (used by "Uruchom GIMP Prosty.vbs")."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
COMMAND = "p=Gimp.get_pdb().lookup_procedure('python-fu-gimp-prosty'); p.run(p.create_config())"


def load_profile_module():
    spec = importlib.util.spec_from_file_location('gimp_prosty_profile', ROOT / 'profile.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    gp = load_profile_module()
    bin_dir = gp.find_gimp_bin()
    if bin_dir is None:
        gp.notify('Nie znaleziono GIMP 3. Zainstaluj GIMP 3 albo ustaw zmienną GIMP_PROSTY_BIN '
                  'na katalog „bin” GIMP-a.', error=True)
        return 1
    if gp.gimp_running():
        gp.notify('GIMP już działa. Panel otworzysz z menu Narzędzia → GIMP Prosty…')
        return 0
    env = dict(os.environ)
    # A terminal locale must not override the language selected in GIMP.
    code = gp.rc_get(gp.read(gp.profile_dir() / 'gimprc'), 'language')
    if code:
        code = code.strip('"')
        env.update(LANGUAGE=code, LANG=code + '.UTF-8', LC_ALL=code + '.UTF-8')
    subprocess.Popen([str(bin_dir / 'gimp-3.exe'), '--batch-interpreter=python-fu-eval', '-b', COMMAND],
                     env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
