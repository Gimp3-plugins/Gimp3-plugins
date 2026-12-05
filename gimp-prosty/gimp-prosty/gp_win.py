"""Windows specifics: single instance, window lookup, start-up detection."""
import hashlib
import os
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp

from gp_text import TITLE

# --- single instance (Windows) -------------------------------------------------------------------

_MUTEX = []


def mutex_name():
    """One panel per GIMP profile (a test profile does not block the user's panel)."""
    return 'Local\\GimpProstyPanel-' + hashlib.sha1(str(Gimp.directory()).lower().encode('utf-8')).hexdigest()[:12]


def acquire_single_instance(name=None):
    """True when this process may show the panel; False when another panel is already open."""
    if os.name != 'nt':
        return True
    name = name or mutex_name()
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        return True
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _MUTEX.append(handle)
    return True


def release_single_instance():
    if os.name == 'nt':
        import ctypes
        while _MUTEX:
            ctypes.windll.kernel32.CloseHandle(_MUTEX.pop())


def focus_existing_panel():
    if os.name != 'nt':
        return
    import ctypes
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, TITLE)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)


# --- start-up together with GIMP -------------------------------------------------------------------

def parent_process_name():
    """Executable path of the process that started this plug-in (GIMP itself)."""
    if os.name != 'nt':
        return ''
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, os.getppid())  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ''
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ''
    finally:
        kernel32.CloseHandle(handle)


def detach_console():
    """GIMP runs Python plug-ins with python.exe; without this a terminal window stays open next to
    the panel. The plug-in talks to GIMP through pipes, so the console is not needed."""
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.FreeConsole()


def started_by_gimp_gui():
    """False in gimp-console (batch jobs, tests): the panel must never open there."""
    if os.name != 'nt':
        return os.environ.get('DISPLAY') is not None or os.environ.get('WAYLAND_DISPLAY') is not None
    name = Path(parent_process_name()).name.lower()
    return name.startswith('gimp') and 'console' not in name


def _visible_windows(pid):
    """[(hwnd, title, area, owner, has_title_bar)] of the visible top-level windows of process `pid`."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetWindow.restype = wintypes.HWND
    caption = 0x00C00000  # WS_CAPTION; the start-up splash screen has no title bar
    found = []

    def collect(hwnd, _param):
        owner_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if owner_pid.value == pid and user32.IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, title, 512)
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            style = user32.GetWindowLongW(hwnd, -16)  # GWL_STYLE
            found.append((hwnd, title.value, area, user32.GetWindow(hwnd, 4),  # GW_OWNER
                          style & caption == caption))
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(collect), 0)
    return found


def gimp_main_window():
    """Handle of GIMP's main window, or None while GIMP is still starting (splash screen)."""
    if os.name != 'nt' or not started_by_gimp_gui():
        return None
    # The splash screen ("GIMP Startup", translated) is also a large GIMP window, but without a title bar.
    candidates = [(area, hwnd) for hwnd, title, area, owner, has_title_bar in _visible_windows(os.getppid())
                  if not owner and has_title_bar and title and area >= 640 * 480]
    return max(candidates)[1] if candidates else None
