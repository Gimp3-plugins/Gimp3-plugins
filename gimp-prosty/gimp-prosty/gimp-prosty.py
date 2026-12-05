#!/usr/bin/env python3
"""GIMP Prosty: a small, native task panel for GIMP 3.2. GPL-3.0-or-later."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, GimpUi, Gtk, GLib, Gio, GObject, Gegl  # noqa: F401

import gp_layout  # noqa: F401
from gp_text import *  # noqa: F401,F403
from gp_text import _  # noqa: F401
from gp_features import *  # noqa: F401,F403
from gp_ops import *  # noqa: F401,F403
from gp_win import *  # noqa: F401,F403
from gp_panel import SimplePanel

PROCEDURE = 'python-fu-gimp-prosty'
EXTENSION = 'extension-gimp-prosty'  # started by GIMP at every launch


def run(procedure, config, data):
    if not acquire_single_instance():
        focus_existing_panel()
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())
    detach_console()
    GimpUi.init('gimp-prosty')
    SimplePanel()
    Gtk.main()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


def run_at_startup(procedure, config, data):
    """Runs automatically when GIMP starts: opens the panel once GIMP's main window is up."""
    # GIMP's start-up waits until a persistent procedure reports that it is ready; report it at once.
    # (persistent_enable() only lets GLib's main loop handle messages from GIMP; it is not that signal.)
    procedure.persistent_ready()
    procedure.get_plug_in().persistent_enable()
    if started_by_gimp_gui() and autostart_enabled() and acquire_single_instance():
        detach_console()
        GimpUi.init('gimp-prosty')
        waited = {'ticks': 0}

        def show_when_ready():
            waited['ticks'] += 1
            if os.name == 'nt' and gimp_main_window() is None and waited['ticks'] < 240:
                return GLib.SOURCE_CONTINUE  # still the splash screen; check again in 0.5 s (max. 2 min)
            SimplePanel()
            return GLib.SOURCE_REMOVE
        GLib.timeout_add(500, show_when_ready)
        Gtk.main()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


class GimpProsty(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False, None, None

    def do_query_procedures(self):
        return [PROCEDURE, EXTENSION]

    def do_create_procedure(self, name):
        if name == EXTENSION:
            # A persistent procedure without arguments is started by GIMP at every launch.
            procedure = Gimp.Procedure.new(self, name, Gimp.PDBProcType.PERSISTENT, run_at_startup, None)
            procedure.set_documentation('Otwiera panel GIMP Prosty przy starcie GIMP-a',
                                        'Można to wyłączyć w panelu (sekcja Interfejs).', name)
            procedure.set_attribution('GIMP Prosty', 'GPL-3.0-or-later', '2026')
            return procedure
        procedure = Gimp.Procedure.new(self, name, Gimp.PDBProcType.PLUGIN, run, None)
        procedure.add_enum_argument('run-mode', 'Run mode', 'Run mode', Gimp.RunMode, Gimp.RunMode.INTERACTIVE,
                                    GObject.ParamFlags.READWRITE)
        procedure.set_menu_label('GIMP Prosty…')
        procedure.add_menu_path('<Image>/Tools')
        procedure.set_documentation('Prosty panel codziennych czynności',
                                    'Otwieranie, rozmiar, kadrowanie, korekty, eksport i przetwarzanie folderu.', name)
        procedure.set_attribution('GIMP Prosty', 'GPL-3.0-or-later', '2026')
        return procedure


if __name__ == '__main__':
    Gimp.main(GimpProsty.__gtype__, sys.argv)
