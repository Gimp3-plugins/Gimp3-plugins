"""Install/restore the simple GIMP workspace. Changes are applied only while GIMP is closed.

Usage:
    python profile.py install          switch to the simple workspace (backs up the current one)
    python profile.py restore          return to the workspace saved by the last install
    python profile.py status           print the current mode as JSON
    python profile.py apply-pending    wait until GIMP exits, then apply the mode chosen in the panel
"""
import argparse
import datetime
import json
import locale
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
STATE = ROOT / 'profile-state.json'
PENDING = ROOT / 'pending-mode.json'
LOCK = ROOT / 'pending-mode.lock'
LOG = ROOT / 'profile.log'
PLUGIN = 'gimp-prosty'
FILES = ('gimprc', 'sessionrc', 'toolrc')
TOOLS = ('move', 'rect-select', 'crop', 'paintbrush', 'eraser', 'text', 'zoom', 'color-picker')
SETTINGS = {'toolbox-groups': 'no', 'toolbox-wilber': 'no',
            'toolbox-foo-area': 'no', 'toolbox-image-area': 'no',
            'override-theme-icon-size': 'yes', 'custom-icon-size': 'large', 'font-relative-size': '1.1'}
MANAGED_KEYS = tuple(SETTINGS) + ('language',)
GIMP_PROCESS = re.compile(r'^gimp(-console)?(-\d+(\.\d+)?)?\.exe$', re.IGNORECASE)
SESSIONRC = '''# GIMP Prosty workspace
(session-info "toplevel"
 (factory-entry "gimp-single-image-window")
 (position 0 0) (size 1400 900) (open-on-exit)
 (aux-info (left-docks-width "220") (right-docks-width "240") (maximized "yes"))
 (gimp-toolbox (side left)
  (book (current-page 0)
   (dockable "gimp-tool-options" (tab-style text))
   (dockable "gimp-undo-history" (tab-style text))))
 (gimp-dock (side right)
  (book (current-page 0)
   (dockable "gimp-layer-list" (tab-style text) (preview-size 48)))))
(hide-docks no)
(single-window-mode yes)
(show-tabs yes)
(tabs-position 0)
'''


class UserError(Exception):
    """A problem the user can fix; reported without a traceback."""


# --- locating GIMP ---------------------------------------------------------------------------

def gimp_bin_candidates():
    env = os.environ
    if env.get('GIMP_PROSTY_BIN'):
        yield Path(env['GIMP_PROSTY_BIN'])
    if env.get('LOCALAPPDATA'):
        yield Path(env['LOCALAPPDATA']) / 'Programs' / 'GIMP 3' / 'bin'
    for var in ('ProgramFiles', 'ProgramW6432', 'ProgramFiles(x86)'):
        if env.get(var):
            yield Path(env[var]) / 'GIMP 3' / 'bin'


def find_gimp_bin():
    """Directory with gimp-3.exe, or None when GIMP 3 is not installed in a known place."""
    for candidate in gimp_bin_candidates():
        if (candidate / 'gimp-3.exe').is_file():
            return candidate
    return None


def gimp_version(bin_dir):
    """'3.2' for a bin directory containing gimp-3.2.exe; None if it cannot be told."""
    versions = []
    for path in bin_dir.glob('gimp-3.*.exe') if bin_dir else ():
        match = re.fullmatch(r'gimp-3\.(\d+)\.exe', path.name, re.IGNORECASE)
        if match:
            versions.append(int(match.group(1)))
    return f'3.{max(versions)}' if versions else None


def profile_dir():
    """The GIMP user profile this tool manages (same rules GIMP uses on Windows)."""
    if os.environ.get('GIMP3_DIRECTORY'):
        return Path(os.environ['GIMP3_DIRECTORY'])
    base = Path(os.environ.get('APPDATA') or Path.home()) / 'GIMP'
    version = gimp_version(find_gimp_bin())
    if version:
        return base / version
    existing = [p for p in base.glob('3.*') if p.is_dir() and re.fullmatch(r'3\.\d+', p.name)]
    if existing:
        return max(existing, key=lambda p: int(p.name.split('.')[1]))
    return base / '3.2'


def gimp_running():
    try:
        out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True,
                             errors='replace', timeout=30,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(GIMP_PROCESS.match(line.split(',', 1)[0].strip('"')) for line in out.splitlines())


def pythonw():
    """Windowless interpreter next to the current one (falls back to the current one)."""
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return str(candidate if candidate.is_file() else sys.executable)


# --- small file helpers ----------------------------------------------------------------------

def read(path):
    return path.read_text(encoding='utf-8') if path.is_file() else ''


def write(path, text):
    """Atomic write: an interrupted run never leaves a half-written GIMP config file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    os.replace(tmp, path)


def rc_get(rc, key):
    match = re.search(r'(?m)^\(' + re.escape(key) + r'[ \t]+(.*)\)[ \t]*$', rc)
    return match.group(1) if match else None


def rc_set(rc, key, value):
    """Replace (or remove, when value is None) a single-line gimprc entry."""
    rc = re.sub(r'(?m)^\(' + re.escape(key) + r'[ \t]+.*\)[ \t]*(\r?\n|\Z)', '', rc)
    if value is None:
        return rc
    if rc and not rc.endswith('\n'):
        rc += '\n'
    return rc + f'({key} {value})\n'


def detect_language(rc):
    match = re.search(r'(?m)^\(prev-language "([^"]+)"\)', rc)
    code = match.group(1) if match else 'en'
    if code.startswith('LANGID-'):
        raw = code[7:]
        try:
            number = int(raw)
        except ValueError:
            try:
                number = int(raw, 16)
            except ValueError:
                number = None
        code = locale.windows_locale.get(number, 'en')
    return code


def load_state():
    if not STATE.is_file():
        return None
    try:
        state = json.loads(STATE.read_text(encoding='utf-8'))
    except ValueError as exc:
        raise UserError(f'Plik {STATE.name} jest uszkodzony ({exc}). Nic nie zmieniono.')
    if not isinstance(state, dict) or 'backup' not in state:
        raise UserError(f'Plik {STATE.name} nie zawiera ścieżki kopii zapasowej. Nic nie zmieniono.')
    return state


def current_mode():
    return 'simple' if STATE.is_file() else 'full'


# --- install / restore -----------------------------------------------------------------------

def make_backup(profile):
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    backup = ROOT / 'backups' / stamp
    counter = 1
    while backup.exists():
        counter += 1
        backup = ROOT / 'backups' / f'{stamp}-{counter}'
    backup.mkdir(parents=True)
    for name in FILES:
        if (profile / name).is_file():
            shutil.copy2(profile / name, backup / name)
    return backup


def patch_gimprc(rc):
    settings = dict(SETTINGS)
    # Keep the user's current GIMP language when GIMP is started from a shell with another locale.
    settings['language'] = rc_get(rc, 'language') or '"' + detect_language(rc) + '"'
    for key, value in settings.items():
        rc = rc_set(rc, key, value)
    return rc


def build_toolrc(old):
    visible = [f'gimp-{tool}-tool' for tool in TOOLS]
    toolrc = '# GIMP toolrc\n(file-version 1)\n'
    toolrc += ''.join(f'(GimpToolInfo "{name}" (visible yes))\n' for name in visible)
    # GIMP adds omitted tools back as visible, so explicitly keep every other known tool hidden.
    for name in dict.fromkeys(re.findall(r'GimpToolInfo "([^"]+)"', old)):
        if name not in visible:
            toolrc += f'(GimpToolInfo "{name}" (visible no))\n'
    return toolrc


def install_plugin(profile):
    target = profile / 'plug-ins' / PLUGIN
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / PLUGIN / f'{PLUGIN}.py', target / f'{PLUGIN}.py')
    # Lets the panel find this project (mode switching). Not inside plug-ins/: GIMP would try to run
    # any file there whose name starts like the folder.
    write(profile / f'{PLUGIN}-project.json', json.dumps({'project': str(ROOT)}, indent=2))


def install(profile=None):
    profile = Path(profile or profile_dir())
    profile.mkdir(parents=True, exist_ok=True)
    rc = read(profile / 'gimprc')
    old_toolrc = read(profile / 'toolrc')
    state = load_state()
    if state is None:
        # Back up first and record it, so a later failure never loses the user's layout.
        backup = make_backup(profile)
        state = {'version': 2, 'backup': str(backup), 'profile': str(profile),
                 'gimprc': {key: rc_get(rc, key) for key in MANAGED_KEYS}}
        write(STATE, json.dumps(state, indent=2, ensure_ascii=False))
    write(profile / 'gimprc', patch_gimprc(rc))
    write(profile / 'toolrc', build_toolrc(old_toolrc))
    write(profile / 'sessionrc', SESSIONRC)
    install_plugin(profile)
    return state['backup']


def restore(profile=None):
    state = load_state()
    if state is None:
        raise UserError('Brak zapisanej kopii poprzedniego interfejsu: prosty interfejs nie jest '
                        'zainstalowany albo już go przywrócono. Nic nie zmieniono.')
    backup = Path(state['backup'])
    if not backup.is_dir():
        raise UserError(f'Nie znaleziono katalogu kopii zapasowej: {backup}. Nic nie zmieniono.')
    profile = Path(profile or state.get('profile') or profile_dir())
    originals = state.get('gimprc')
    if originals is None:  # state written by the first version of this tool
        backup_rc = read(backup / 'gimprc')
        originals = {key: rc_get(backup_rc, key) for key in MANAGED_KEYS}
    # gimprc: only the entries this tool changed are reverted; other preferences stay as they are.
    rc = read(profile / 'gimprc')
    for key in MANAGED_KEYS:
        rc = rc_set(rc, key, originals.get(key))
    if rc.strip() or (profile / 'gimprc').exists():
        write(profile / 'gimprc', rc)
    # Layout files are restored as a whole; a file missing from the backup did not exist before.
    for name in ('sessionrc', 'toolrc'):
        if (backup / name).is_file():
            shutil.copy2(backup / name, profile / name)
        elif (profile / name).exists():
            (profile / name).unlink()
    # The next install makes a fresh backup of whatever layout the user has then.
    STATE.unlink()
    return str(backup)


# --- deferred switch requested from the panel ------------------------------------------------

RESTART_WINDOW = 120  # seconds: restart GIMP only if it closed soon after "close and restart"


def schedule(mode, restart=False):
    """Called by the panel (inside GIMP): apply `mode` after GIMP exits (and start GIMP again if `restart`)."""
    if mode not in ('simple', 'full'):
        raise ValueError(mode)
    request = {'mode': mode, 'restart': bool(restart), 'requested': datetime.datetime.now().isoformat()}
    write(PENDING, json.dumps(request))
    flags = 0
    if os.name == 'nt':
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    command = [pythonw(), str(ROOT / 'profile.py'), 'apply-pending']
    try:
        # Break away from GIMP's job object so the helper survives GIMP closing.
        helper = subprocess.Popen(command, cwd=str(ROOT), close_fds=True,
                                  creationflags=flags | getattr(subprocess, 'CREATE_BREAKAWAY_FROM_JOB', 0))
    except OSError:
        helper = subprocess.Popen(command, cwd=str(ROOT), close_fds=True, creationflags=flags)
    request['helper'] = helper.pid
    write(PENDING, json.dumps(request))


def read_pending():
    try:
        data = json.loads(PENDING.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get('mode') in ('simple', 'full') else None


def pending_mode():
    data = read_pending()
    return data['mode'] if data else None


def process_alive(pid):
    try:
        out = subprocess.run(['tasklist', '/FI', f'PID eq {int(pid)}', '/FO', 'CSV', '/NH'], capture_output=True,
                             text=True, errors='replace', timeout=30,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return False
    return f'"{int(pid)}"' in out


def ensure_helper():
    """Restart the waiting helper if a scheduled switch outlived it (for example after a reboot)."""
    data = read_pending()
    if data and not process_alive(data.get('helper')):
        schedule(data['mode'])
        return True
    return False


def cancel_pending():
    if PENDING.exists():
        PENDING.unlink()


def acquire_lock(stale_after=600):
    try:
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime > stale_after:
            LOCK.unlink()
        return os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except OSError:
        return None


def start_gimp():
    bin_dir = find_gimp_bin()
    if bin_dir is None:
        return False
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    subprocess.Popen([str(bin_dir / 'gimp-3.exe')], cwd=str(Path.home()), close_fds=True, creationflags=flags,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def restart_requested(data):
    """True for "close and restart" when GIMP closed soon after the request (not hours later)."""
    if not data.get('restart'):
        return False
    try:
        requested = datetime.datetime.fromisoformat(data['requested'])
    except (KeyError, TypeError, ValueError):
        return False
    return (datetime.datetime.now() - requested).total_seconds() <= RESTART_WINDOW


def apply_pending(wait=True, timeout=24 * 3600, poll=3.0, settle=2.0, running=gimp_running, launch=None):
    """Wait for GIMP to exit, then apply the pending mode once.

    Returns the message to show, or None (nothing applied, or GIMP was started again and shows the result).
    """
    deadline = time.monotonic() + timeout
    while wait and running():
        if time.monotonic() > deadline or not PENDING.exists():
            return None
        time.sleep(poll)
    if not PENDING.exists():
        return None
    time.sleep(settle)  # GIMP writes its config files while shutting down
    if running():
        return None
    lock = acquire_lock()
    if lock is None:
        return None  # another helper is applying it
    try:
        data = read_pending()
        if data is None:
            return None
        mode = data['mode']
        if mode == 'simple':
            install()
            message = 'Włączono prosty interfejs GIMP. Zmiana będzie widoczna po uruchomieniu GIMP-a.'
        elif current_mode() == 'simple':
            restore()
            message = 'Przywrócono pełny interfejs GIMP. Panel GIMP Prosty nadal jest w menu Narzędzia.'
        else:
            message = 'Pełny interfejs GIMP jest już aktywny.'
        cancel_pending()
        if restart_requested(data) and (launch or start_gimp)():
            return None
        return message
    finally:
        os.close(lock)
        LOCK.unlink(missing_ok=True)


# --- user-facing entry point -----------------------------------------------------------------

def notify(text, error=False):
    if sys.stdout is not None:
        print(text)
        return
    with open(LOG, 'a', encoding='utf-8') as log:
        log.write(f'{datetime.datetime.now().isoformat(timespec="seconds")} {text}\n')
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, 'GIMP Prosty', 0x10 if error else 0x40)


def main(argv=None):
    parser = argparse.ArgumentParser(description='GIMP Prosty: przełączanie układu interfejsu GIMP.')
    parser.add_argument('action', choices=['install', 'restore', 'status', 'apply-pending'])
    args = parser.parse_args(argv)
    try:
        if args.action == 'status':
            print(json.dumps({'mode': current_mode(), 'pending': pending_mode(),
                              'profile': str(profile_dir()), 'gimp': str(find_gimp_bin())}, indent=2))
            return 0
        if args.action == 'apply-pending':
            message = apply_pending()
            if message:
                notify(message)
            return 0
        if gimp_running():
            raise UserError('Najpierw zamknij GIMP, aby ustawienia nie zostały nadpisane.')
        if args.action == 'install':
            backup = install()
            notify('Zainstalowano GIMP Prosty. Kopia poprzedniego układu: ' + backup)
        else:
            restore()
            notify('Przywrócono poprzedni interfejs. Panel GIMP Prosty nadal jest dostępny w menu Narzędzia.')
        cancel_pending()
        return 0
    except UserError as exc:
        notify(str(exc), error=True)
        return 1
    except Exception as exc:  # keep the window readable for non-technical users
        notify(f'Błąd: {exc}\nPrzywracanie: zamknij GIMP i uruchom „Przywróć poprzedni interfejs.cmd”.', error=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
