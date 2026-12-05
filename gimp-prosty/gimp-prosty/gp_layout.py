"""Install, restore and repair the simple GIMP workspace. Changes are applied only while GIMP is closed.

Everything this tool remembers lives inside the GIMP profile (gimp-prosty-data/), so moving or deleting the
downloaded folder loses neither the state nor the backups, and every GIMP version has its own.

Usage:
    python profile.py install     switch to the simple workspace (backs up the current one)
    python profile.py restore     return to the workspace saved by the last install
    python profile.py repair      return to GIMP's default workspace (when the backup is lost)
    python profile.py status      print the current mode as JSON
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

SOURCE = Path(__file__).resolve().parent  # the plug-in folder (downloaded or installed)
PLUGIN = 'gimp-prosty'
DATA = 'gimp-prosty-data'  # not inside plug-ins/: GIMP would try to run files there
FILES = ('gimprc', 'sessionrc', 'toolrc')
ALL_TOOLS = (
    'move', 'rect-select', 'ellipse-select', 'free-select', 'fuzzy-select', 'by-color-select', 'iscissors',
    'foreground-select', 'crop', 'unified-transform', 'rotate', 'scale', 'shear', 'perspective', 'flip', 'align',
    'transform-3d', 'handle-transform', 'warp', 'cage', 'bucket-fill', 'gradient', 'paintbrush', 'pencil',
    'airbrush', 'ink', 'mypaint-brush', 'eraser', 'clone', 'perspective-clone', 'heal', 'smudge', 'convolve',
    'dodge-burn', 'path', 'text', 'color-picker', 'measure', 'zoom', 'brightness-contrast', 'threshold',
    'levels', 'curves', 'offset', 'gegl')
DEFAULT_TOOLS = (
    'move', 'rect-select', 'ellipse-select', 'free-select', 'fuzzy-select', 'crop', 'unified-transform',
    'bucket-fill', 'gradient', 'paintbrush', 'pencil', 'eraser', 'clone', 'heal', 'text', 'color-picker', 'zoom')
SETTINGS = {'toolbox-groups': 'no', 'toolbox-wilber': 'no',
            'toolbox-foo-area': 'no', 'toolbox-image-area': 'no',
            'override-theme-icon-size': 'yes', 'custom-icon-size': 'large', 'font-relative-size': '1.1'}
MANAGED_KEYS = tuple(SETTINGS) + ('language',)
MODES = ('simple', 'full', 'default')
GIMP_PROCESS = re.compile(r'^gimp(-console)?(-\d+(\.\d+)?)?\.exe$', re.IGNORECASE)
SESSIONRC = '''# GIMP Prosty workspace
(session-info "toplevel"
 (factory-entry "gimp-single-image-window")
 (position 0 0) (size 1400 900) (open-on-exit)
 (aux-info (left-docks-width "260") (right-docks-width "240") (maximized "yes"))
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
LOST_BACKUP = ('GIMP ma prosty układ, ale brakuje kopii poprzedniego. Użyj w panelu „Przywróć domyślny układ GIMP-a” '
               'albo uruchom: python profile.py repair')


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
    """True when GIMP runs, and also when that cannot be told (never overwrite settings on a guess)."""
    try:
        result = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True,
                                errors='replace', timeout=30,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return True
    return any(GIMP_PROCESS.match(line.split(',', 1)[0].strip('"')) for line in result.stdout.splitlines())


def pythonw():
    """Windowless interpreter next to the current one (falls back to the current one)."""
    candidate = Path(sys.executable).with_name('pythonw.exe')
    return str(candidate if candidate.is_file() else sys.executable)


# --- small file helpers ----------------------------------------------------------------------

def data_dir(profile=None):
    return Path(profile or profile_dir()) / DATA


def read(path):
    return path.read_text(encoding='utf-8', errors='surrogateescape') if path.is_file() else ''


def write(path, text):
    """Atomic write: an interrupted run never leaves a half-written GIMP config file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8', errors='surrogateescape', newline='\n') as handle:
        handle.write(text)
    os.replace(tmp, path)


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def rc_get(rc, key):
    match = re.search(r'(?m)^\(' + re.escape(key) + r'[ \t]+(.*)\)[ \t\r]*$', rc)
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


def looks_simple(rc):
    """True when gimprc carries this tool's workspace settings."""
    return all(rc_get(rc, key) == SETTINGS[key]
               for key in ('toolbox-groups', 'toolbox-wilber', 'override-theme-icon-size', 'custom-icon-size'))


# --- toolbox ---------------------------------------------------------------------------------

def tool_entries(toolrc):
    """[(short name, visible)] in the order of a toolrc (grouped tools included)."""
    entries = []
    for block in re.split(r'(?=\(GimpTool(?:Info|Group) )', toolrc):
        match = re.match(r'\(GimpToolInfo "gimp-([^"]+)-tool"', block)
        if match:
            visible = re.search(r'\(visible (yes|no)\)', block)
            entries.append((match.group(1), not visible or visible.group(1) == 'yes'))
    return entries


def visible_tools(toolrc):
    return [name for name, visible in tool_entries(toolrc) if visible]


def build_toolrc(old, tools=DEFAULT_TOOLS):
    """A toolrc showing exactly `tools`. GIMP shows omitted tools, so every known one is listed."""
    known = dict.fromkeys(list(ALL_TOOLS) + [name for name, _visible in tool_entries(old)])
    tools = [name for name in dict.fromkeys(tools) if name in known]
    lines = [f'(GimpToolInfo "gimp-{name}-tool" (visible yes))' for name in tools]
    lines += [f'(GimpToolInfo "gimp-{name}-tool" (visible no))' for name in known if name not in tools]
    return '# GIMP toolrc\n(file-version 1)\n' + '\n'.join(lines) + '\n'


def saved_tools(profile=None):
    data = read_json(data_dir(profile) / 'tools.json') or {}
    tools = [name for name in data.get('tools') or [] if isinstance(name, str)]
    return tools or None


def save_tools(profile, tools):
    write(data_dir(profile) / 'tools.json', json.dumps({'tools': list(tools)}, indent=2))


def selected_tools(profile=None):
    """The tools of the simple toolbox: what it shows now, else the saved choice, else the default."""
    profile = Path(profile or profile_dir())
    current = visible_tools(read(profile / 'toolrc')) if load_state(profile) else []
    return current or saved_tools(profile) or list(DEFAULT_TOOLS)


# --- state -----------------------------------------------------------------------------------

def load_state(profile=None):
    path = data_dir(profile) / 'state.json'
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        raise UserError(f'Plik {path} jest uszkodzony ({exc}). Nic nie zmieniono.')
    if not isinstance(state, dict) or not isinstance(state.get('backup'), str):
        raise UserError(f'Plik {path} nie wskazuje kopii zapasowej. Nic nie zmieniono.')
    return state


def save_state(profile, state):
    write(data_dir(profile) / 'state.json', json.dumps(state, indent=2, ensure_ascii=False))


def current_mode(profile=None):
    profile = Path(profile or profile_dir())
    if (data_dir(profile) / 'state.json').is_file() or looks_simple(read(profile / 'gimprc')):
        return 'simple'
    return 'full'


def backup_path(profile, state):
    return data_dir(profile) / 'backups' / state['backup']


def make_backup(profile, source=None):
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    base = data_dir(profile) / 'backups'
    backup, counter = base / stamp, 1
    while backup.exists():
        counter += 1
        backup = base / f'{stamp}-{counter}'
    backup.mkdir(parents=True)
    for name in FILES:
        if (Path(source or profile) / name).is_file():
            shutil.copy2(Path(source or profile) / name, backup / name)
    return backup


def migrate_legacy_state(profile):
    """Version 1.0 kept profile-state.json in the downloaded folder; take it over into the profile."""
    roots = [SOURCE.parent]
    pointer = read_json(profile / f'{PLUGIN}-project.json') or {}
    if isinstance(pointer.get('project'), str):
        roots.append(Path(pointer['project']))
    for root in roots:
        legacy = root / 'profile-state.json'
        old = read_json(legacy)
        if not old or not isinstance(old.get('backup'), str) or not Path(old['backup']).is_dir():
            continue
        if old.get('profile') and Path(old['profile']).resolve() != profile.resolve():
            continue
        backup = make_backup(profile, old['backup'])
        originals = old.get('gimprc')
        if originals is None:
            originals = {key: rc_get(read(backup / 'gimprc'), key) for key in MANAGED_KEYS}
        state = {'version': 3, 'backup': backup.name, 'gimprc': originals, 'original_unknown': False}
        save_state(profile, state)
        legacy.replace(legacy.with_name(legacy.name + '.migrated'))
        return state
    return None


# --- install / restore / repair --------------------------------------------------------------

def patch_gimprc(rc):
    settings = dict(SETTINGS)
    # Keep the user's current GIMP language when GIMP is started from a shell with another locale.
    settings['language'] = rc_get(rc, 'language') or '"' + detect_language(rc) + '"'
    for key, value in settings.items():
        rc = rc_set(rc, key, value)
    return rc


def install_plugin(profile):
    target = Path(profile) / 'plug-ins' / PLUGIN
    target.mkdir(parents=True, exist_ok=True)
    if target.resolve() != SOURCE.resolve():
        for source in SOURCE.glob('*.py'):
            shutil.copy2(source, target / source.name)
    (Path(profile) / f'{PLUGIN}-project.json').unlink(missing_ok=True)  # written by version 1.0


def install(profile=None, tools=None):
    """Switch to the simple workspace; returns the folder with the backup of the previous one."""
    profile = Path(profile or profile_dir())
    if tools is not None:
        tools = [name for name in tools if name in ALL_TOOLS]
        if not tools:
            raise UserError('Wybierz co najmniej jedno narzędzie. Nic nie zmieniono.')
    profile.mkdir(parents=True, exist_ok=True)
    rc = read(profile / 'gimprc')
    old_toolrc = read(profile / 'toolrc')
    state = load_state(profile)
    was_simple = state is not None
    if state is None:
        state = migrate_legacy_state(profile)
    if state is None:
        # Back up first and record it, so a later failure never loses the user's layout.
        unknown = looks_simple(rc)  # already simple: this copy is not the user's original
        backup = make_backup(profile)
        state = {'version': 3, 'backup': backup.name, 'original_unknown': unknown,
                 'gimprc': {key: rc_get(rc, key) for key in MANAGED_KEYS}}
        save_state(profile, state)
    if tools is None:
        tools = (visible_tools(old_toolrc) if was_simple else None) or saved_tools(profile) or DEFAULT_TOOLS
    keep = was_simple or looks_simple(rc)  # the windows are already arranged for the simple layout
    sessionrc = read(profile / 'sessionrc') if keep else read(data_dir(profile) / 'simple-sessionrc')
    write(profile / 'gimprc', patch_gimprc(rc))
    write(profile / 'toolrc', build_toolrc(old_toolrc, tools))
    write(profile / 'sessionrc', sessionrc or SESSIONRC)
    save_tools(profile, tools)
    install_plugin(profile)
    return str(backup_path(profile, state))


def remember_simple_layout(profile):
    """Keep what the user changed in the simple workspace for the next switch to it."""
    tools = visible_tools(read(profile / 'toolrc'))
    if tools:
        save_tools(profile, tools)
    if read(profile / 'sessionrc'):
        write(data_dir(profile) / 'simple-sessionrc', read(profile / 'sessionrc'))


def restore(profile=None):
    profile = Path(profile or profile_dir())
    state = load_state(profile) or migrate_legacy_state(profile)
    if state is None:
        if looks_simple(read(profile / 'gimprc')):
            raise UserError(LOST_BACKUP + ' Nic nie zmieniono.')
        raise UserError('Brak zapisanej kopii poprzedniego interfejsu: prosty interfejs nie jest '
                        'zainstalowany albo już go przywrócono. Nic nie zmieniono.')
    if state.get('original_unknown'):
        return reset_defaults(profile)
    backup = backup_path(profile, state)
    if not backup.is_dir():
        raise UserError(f'Nie znaleziono katalogu kopii zapasowej: {backup}. Nic nie zmieniono.')
    remember_simple_layout(profile)
    originals = state.get('gimprc') or {}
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
        else:
            (profile / name).unlink(missing_ok=True)
    # The next install makes a fresh backup of whatever layout the user has then.
    (data_dir(profile) / 'state.json').unlink()
    return str(backup)


def reset_defaults(profile=None):
    """GIMP's own default workspace; the files as they are now are copied to a backup first."""
    profile = Path(profile or profile_dir())
    backup = make_backup(profile)
    if load_state_safely(profile):
        remember_simple_layout(profile)
    rc = read(profile / 'gimprc')
    for key in SETTINGS:  # the language stays
        rc = rc_set(rc, key, None)
    if (profile / 'gimprc').exists():
        write(profile / 'gimprc', rc)
    for name in ('sessionrc', 'toolrc'):
        (profile / name).unlink(missing_ok=True)
    (data_dir(profile) / 'state.json').unlink(missing_ok=True)
    return str(backup)


def load_state_safely(profile):
    try:
        return load_state(profile)
    except UserError:
        return None


# --- deferred switch requested from the panel ------------------------------------------------

RESTART_WINDOW = 120  # seconds: restart GIMP only if it closed soon after "close and restart"


def schedule(mode, restart=False, profile=None, tools=None):
    """Called by the panel (inside GIMP): apply `mode` after GIMP exits (and start GIMP again if `restart`)."""
    if mode not in MODES:
        raise ValueError(mode)
    profile = Path(profile or profile_dir())
    pending = data_dir(profile) / 'pending-mode.json'
    request = {'mode': mode, 'restart': bool(restart), 'requested': datetime.datetime.now().isoformat()}
    if tools is not None:
        request['tools'] = list(tools)
    write(pending, json.dumps(request))
    request['helper'] = start_helper(profile)
    write(pending, json.dumps(request))


def start_helper(profile):
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    command = [pythonw(), str(SOURCE / 'gp_layout.py'), 'apply-pending', '--profile', str(profile)]
    options = {'cwd': str(data_dir(profile)), 'close_fds': True}
    try:
        # Break away from GIMP's job object so the helper survives GIMP closing.
        helper = subprocess.Popen(command, creationflags=flags | getattr(subprocess, 'CREATE_BREAKAWAY_FROM_JOB', 0),
                                  **options)
    except OSError:
        helper = subprocess.Popen(command, creationflags=flags, **options)
    return helper.pid


def read_pending(profile=None):
    data = read_json(data_dir(profile) / 'pending-mode.json')
    return data if data and data.get('mode') in MODES else None


def pending_mode(profile=None):
    data = read_pending(profile)
    return data['mode'] if data else None


def process_alive(pid):
    try:
        out = subprocess.run(['tasklist', '/FI', f'PID eq {int(pid)}', '/FO', 'CSV', '/NH'], capture_output=True,
                             text=True, errors='replace', timeout=30,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return False
    return f'"{int(pid)}"' in out


def ensure_helper(profile=None):
    """Restart the waiting helper if a scheduled switch outlived it (for example after a reboot)."""
    data = read_pending(profile)
    if data and not process_alive(data.get('helper')):
        schedule(data['mode'], profile=profile, tools=data.get('tools'))
        return True
    return False


def cancel_pending(profile=None):
    (data_dir(profile) / 'pending-mode.json').unlink(missing_ok=True)


def acquire_lock(lock, stale_after=600):
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        if lock.exists() and time.time() - lock.stat().st_mtime > stale_after:
            lock.unlink()
        return os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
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


def apply_pending(profile=None, wait=True, timeout=24 * 3600, poll=3.0, settle=2.0, running=gimp_running,
                  launch=None):
    """Wait for GIMP to exit, then apply the pending mode once.

    Returns the message to show, or None (nothing applied, or GIMP was started again and shows the result).
    """
    profile = Path(profile or profile_dir())
    pending = data_dir(profile) / 'pending-mode.json'
    deadline = time.monotonic() + timeout
    while wait and running():
        if time.monotonic() > deadline or not pending.exists():
            return None
        time.sleep(poll)
    if not pending.exists():
        return None
    time.sleep(settle)  # GIMP writes its config files while shutting down
    if running():
        return None
    lock_path = data_dir(profile) / 'pending-mode.lock'
    lock = acquire_lock(lock_path)
    if lock is None:
        return None  # another helper is applying it
    try:
        data = read_pending(profile)
        if data is None:
            return None
        mode = data['mode']
        if mode == 'simple':
            install(profile, tools=data.get('tools'))
            message = 'Włączono prosty interfejs GIMP. Zmiana będzie widoczna po uruchomieniu GIMP-a.'
        elif mode == 'default' or (current_mode(profile) == 'simple' and not load_state(profile)):
            reset_defaults(profile)
            message = 'Przywrócono domyślny układ GIMP-a. Panel GIMP Prosty nadal jest w menu Narzędzia.'
        elif current_mode(profile) == 'simple':
            restore(profile)
            message = 'Przywrócono pełny interfejs GIMP. Panel GIMP Prosty nadal jest w menu Narzędzia.'
        else:
            message = 'Pełny interfejs GIMP jest już aktywny.'
        cancel_pending(profile)
        if restart_requested(data) and (launch or start_gimp)():
            return None
        return message
    finally:
        os.close(lock)
        lock_path.unlink(missing_ok=True)


# --- user-facing entry point -----------------------------------------------------------------

def notify(text, error=False, profile=None):
    if sys.stdout is not None:
        print(text)
        return
    log_path = data_dir(profile) / 'profile.log'
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, 'a', encoding='utf-8') as log:
        log.write(f'{datetime.datetime.now().isoformat(timespec="seconds")} {text}\n')
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, 'GIMP Prosty – komunikat', 0x10 if error else 0x40)


def main(argv=None):
    parser = argparse.ArgumentParser(description='GIMP Prosty: przełączanie układu interfejsu GIMP.')
    parser.add_argument('action', choices=['install', 'restore', 'repair', 'status', 'apply-pending'])
    parser.add_argument('--profile', help='katalog profilu GIMP-a (domyślnie wykrywany)')
    args = parser.parse_args(argv)
    profile = Path(args.profile) if args.profile else None
    try:
        profile = profile or profile_dir()
        if args.action == 'status':
            print(json.dumps({'mode': current_mode(profile), 'pending': pending_mode(profile),
                              'tools': selected_tools(profile), 'profile': str(profile),
                              'gimp': str(find_gimp_bin())}, indent=2))
            return 0
        if args.action == 'apply-pending':
            message = apply_pending(profile)
            if message:
                notify(message, profile=profile)
            return 0
        if gimp_running():
            raise UserError('Najpierw zamknij GIMP, aby ustawienia nie zostały nadpisane.')
        if args.action == 'install':
            backup = install(profile)
            notify('Zainstalowano GIMP Prosty. Kopia poprzedniego układu: ' + backup, profile=profile)
        elif args.action == 'restore':
            restore(profile)
            notify('Przywrócono poprzedni interfejs. Panel GIMP Prosty nadal jest dostępny w menu Narzędzia.',
                   profile=profile)
        else:
            backup = reset_defaults(profile)
            notify('Przywrócono domyślny układ GIMP-a. Kopia plików sprzed naprawy: ' + backup, profile=profile)
        cancel_pending(profile)
        return 0
    except UserError as exc:
        notify(str(exc), error=True, profile=profile)
        return 1
    except Exception as exc:  # keep the window readable for non-technical users
        notify(f'Błąd: {exc}\nNaprawa: zamknij GIMP i uruchom: python profile.py repair', error=True, profile=profile)
        return 2


if __name__ == '__main__':
    sys.exit(main())
