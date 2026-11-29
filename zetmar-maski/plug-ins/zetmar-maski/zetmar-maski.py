#!/usr/bin/env python3
"""Zetmar Maski — GIMP 3. SPDX-License-Identifier: MIT."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi  # noqa: E402

gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gegl, Gimp, GLib, GObject  # noqa: E402

from zm_core import COLOR_SPACES, MAX_BLUR, OUTPUTS, SOURCES, TONES, Settings  # noqa: E402
from zm_i18n import _  # noqa: E402

PROC = 'python-fu-zetmar-maski'
EDIT_PROC = 'python-fu-zetmar-maski-edit'
LABELS = {'low': 'Początek zakresu', 'high': 'Koniec zakresu', 'feather': 'Łagodność przejścia',
          'red': 'Czerwony', 'green': 'Zielony', 'blue': 'Niebieski', 'tolerance': 'Tolerancja koloru',
          'color_softness': 'Łagodność koloru', 'invert': 'Odwróć maskę',
          'color_enabled': 'Ogranicz do koloru', 'selection': 'Ogranicz do zaznaczenia',
          'tone': 'Krzywa jasności', 'degree': 'Stopień maski klasycznej', 'color_space': 'Sposób porównania koloru',
          'contrast': 'Kontrast maski', 'blur': 'Rozmycie maski (px)', 'source': 'Źródło pikseli'}
CHOICES = {'tone': TONES, 'color_space': COLOR_SPACES, 'source': SOURCES}


def settings_from(config):
    return Settings(**{key: config.get_property(key.replace('_', '-')) for key in Settings.__dataclass_fields__})


def _failure(procedure, exc):
    return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, GLib.Error(str(exc)))


def _run_with_progress(interactive, work):
    """Run work(progress); interactively in a window with a Cancel button."""
    if not interactive:
        return work(None)
    from zm_ui import ProgressWindow
    window = ProgressWindow()
    try:
        return work(window.update)
    finally:
        window.close()


def run(procedure, run_mode, image, drawables, config, data):
    try:
        from zm_gimp import Cancelled, apply, target
        layer = target(image, drawables)
        interactive = run_mode == Gimp.RunMode.INTERACTIVE
        if interactive:
            from zm_ui import dialog
            if not dialog(image, layer, config):
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        settings = settings_from(config)
        output, name = config.get_property('output'), config.get_property('name') or 'Zetmar Maski'
        try:
            _run_with_progress(interactive, lambda p: apply(image, layer, settings, output, name, p))
        except Cancelled:
            return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)
    except Exception as exc:  # noqa: BLE001 - every error is reported to GIMP
        return _failure(procedure, exc)


def run_edit(procedure, run_mode, image, drawables, config, data):
    try:
        from zm_gimp import Cancelled, edit_target, reedit
        dest, layer, stored, _meta = edit_target(image, drawables)
        interactive = run_mode == Gimp.RunMode.INTERACTIVE
        if interactive:
            from zm_ui import dialog
            if not dialog(image, layer, config, initial=stored, edit=True):
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        settings = settings_from(config)
        try:
            _run_with_progress(interactive, lambda p: reedit(image, dest, layer, settings, p))
        except Cancelled:
            return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)
    except Exception as exc:  # noqa: BLE001
        return _failure(procedure, exc)


def add_settings_arguments(p):
    rw = GObject.ParamFlags.READWRITE
    for key, default in Settings().as_dict().items():
        nick, label = key.replace('_', '-'), _(LABELS[key])
        if key in CHOICES:
            choice = Gimp.Choice.new()
            for i, (value, text) in enumerate(CHOICES[key]):
                choice.add(value, i, _(text), '')
            p.add_choice_argument(nick, label, label, choice, default, rw)
        elif type(default) is bool:
            p.add_boolean_argument(nick, label, label, default, rw)
        elif key == 'degree':
            p.add_int_argument(nick, label, label, 1, 5, default, rw)
        elif key == 'blur':
            p.add_double_argument(nick, label, label, 0., MAX_BLUR, default, rw)
        else:
            p.add_double_argument(nick, label, label, 0., 1., default, rw)


class ZetmarMaski(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROC, EDIT_PROC]

    def do_set_i18n(self, name):
        return False

    def do_create_procedure(self, name):
        Gegl.init(None)
        edit = name == EDIT_PROC
        p = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, run_edit if edit else run, None)
        p.set_menu_label(_('Edytuj maskę Zetmar…') if edit else _('Maski jasności i koloru…'))
        p.add_menu_path('<Image>/Filters/Zetmar')
        p.set_image_types('RGB*')
        p.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE)
        if edit:
            p.set_documentation(_('Zmień ustawienia maski utworzonej przez Zetmar Maski.'),
                                _('Przelicza maskę lub kanał w miejscu, na podstawie zapisanych ustawień.'), None)
        else:
            p.set_documentation(_('Twórz maski jasności i koloru z podglądem.'),
                                _('Maska warstwy, kanał lub zaznaczenie. Obliczenia bez zmiany pikseli źródła.'), None)
        p.set_attribution('Marek Zettel', 'Marek Zettel', '2026')
        add_settings_arguments(p)
        if not edit:
            rw = GObject.ParamFlags.READWRITE
            choice = Gimp.Choice.new()
            for i, (nick, label) in enumerate(OUTPUTS):
                choice.add(nick, i, _(label), '')
            p.add_choice_argument('output', _('Wynik'), _('Sposób zapisania maski'), choice, 'new-layer', rw)
            p.add_string_argument('name', _('Nazwa'), _('Nazwa warstwy lub kanału'), 'Zetmar Maski', rw)
        return p


if __name__ == '__main__':
    Gimp.main(ZetmarMaski.__gtype__, sys.argv)
