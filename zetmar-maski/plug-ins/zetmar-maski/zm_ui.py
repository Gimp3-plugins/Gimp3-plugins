"""GTK3 mask panel (Polish or English). SPDX-License-Identifier: MIT."""
import math
from array import array
from itertools import repeat
from operator import add, mul, rshift, sub, truediv
from pathlib import Path

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('GimpUi', '3.0')
from gi.repository import Gdk, GdkPixbuf, GimpUi, GLib, Gtk  # noqa: E402

from zm_core import (COLOR_SPACES, MAX_BLUR, OUTPUTS, PRESETS, SOURCES, TONES,  # noqa: E402
                     Settings, dumps, histogram, loads, luma, tone_lut)
from zm_gimp import preview, preview_mask  # noqa: E402
from zm_i18n import _  # noqa: E402

HINT = 'Białe obszary maski przepuszczają korektę, czarne ją ukrywają.'
VIEWS = ('Czarno-biała maska', 'Czerwona nakładka — obszar wybrany', 'Oryginalne zdjęcie')
RANGE_KEYS = ('low', 'high', 'feather')
_ui_ready = False


def _init_ui():
    global _ui_ready
    if not _ui_ready:
        GimpUi.init('zetmar-maski')
        _ui_ready = True


def preview_size():
    """Largest preview edge that leaves room for the dialog on the current screen."""
    display = Gdk.Display.get_default()
    monitor = (display.get_primary_monitor() or display.get_monitor(0)) if display else None
    if monitor is None:
        return 640
    return max(240, min(640, monitor.get_workarea().height - 360))


def _combo(items):
    combo = Gtk.ComboBoxText()
    for nick, label in items:
        combo.append(nick, _(label))
    return combo


def _bytes255(values):
    return bytes(map(round, map(mul, values, repeat(255.0))))


class Panel:
    def __init__(self, image, layer, config, initial=None, edit=False):
        _init_ui()
        self.image, self.layer, self.config, self.edit = image, layer, config, edit
        self.pending = 0
        self.loading = False
        self.closed = False
        self.pick = None
        self.current = None
        self.size = preview_size()
        title = _('Zetmar Maski — edycja maski') if edit else _('Zetmar Maski — jasność i kolor')
        self.win = Gtk.Dialog(title=title, use_header_bar=True)
        self.win.add_button(_('Anuluj'), Gtk.ResponseType.CANCEL)
        self.win.add_button(_('Zastosuj zmiany') if edit else _('Utwórz maskę'), Gtk.ResponseType.OK)
        self.win.set_default_response(Gtk.ResponseType.OK)
        self.win.set_resizable(True)
        self.win.set_default_size(self.size + 420, min(self.size + 60, 760))
        self.win.connect('response', self.validate_response)
        content = self.win.get_content_area()
        content.set_border_width(16)
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
        content.pack_start(root, True, True, 0)
        root.pack_start(self._build_preview(), True, True, 0)
        root.pack_start(self._build_controls(), False, False, 0)
        if initial is None:
            initial = Settings(**{k: config.get_property(k.replace('_', '-')) for k in Settings.__dataclass_fields__})
        self.load_preview(initial.source)
        self.set_settings(initial)
        self.win.show_all()
        self.render()

    # ---- layout -------------------------------------------------------
    def _build_preview(self):
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        title = Gtk.Label(xalign=0)
        title.set_markup(f"<b>{GLib.markup_escape_text(_('Podgląd maski'))}</b>")
        left.pack_start(title, False, False, 0)
        self.view = Gtk.ComboBoxText()
        for text in VIEWS:
            self.view.append_text(_(text))
        self.view.set_active(0)
        self.view.connect('changed', self.changed)
        left.pack_start(self.view, False, False, 0)
        frame = Gtk.Frame()
        self.event = Gtk.EventBox()
        self.picture = Gtk.Image()
        self.event.add(self.picture)
        self.event.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.event.connect('button-press-event', self.clicked)
        frame.add(self.event)
        left.pack_start(frame, True, True, 0)
        self.hint = Gtk.Label(label=_(HINT), xalign=0)
        self.hint.set_line_wrap(True)
        left.pack_start(self.hint, False, False, 0)
        self.source_label = Gtk.Label(xalign=0)
        self.source_label.set_line_wrap(True)
        self.source_label.get_style_context().add_class('dim-label')
        left.pack_start(self.source_label, False, False, 0)
        return left

    def _build_controls(self):
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        scroll.set_min_content_width(340)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.set_margin_end(10)
        scroll.add(right)
        self.controls = {}

        self.heading(right, _('1. Zakres jasności'))
        self.choice(right, 'tone', TONES, self.tone_changed)
        self.preset = Gtk.ComboBoxText()
        self.preset.append('', _('Własne ustawienia'))
        for name in PRESETS:
            self.preset.append(name, _(name))
        self.preset.set_active(0)
        self.preset.connect('changed', self.choose_preset)
        right.pack_start(self.preset, False, False, 0)
        self.hist_area = Gtk.DrawingArea()
        self.hist_area.set_size_request(-1, 72)
        self.hist_area.set_tooltip_text(_('Histogram jasności podglądu; czerwona linia pokazuje siłę maski.'))
        self.hist_area.connect('draw', self.draw_histogram)
        right.pack_start(self.hist_area, False, False, 0)
        self.tone_picker = Gtk.ToggleButton(label=_('Pobierz zakres ze zdjęcia'))
        self.tone_picker.connect('toggled', self.picker_toggled, 'tone')
        right.pack_start(self.tone_picker, False, False, 0)
        for key, text in zip(RANGE_KEYS, ('Początek zakresu', 'Koniec zakresu', 'Łagodność przejścia')):
            self.slider(right, key, _(text)).connect('value-changed', self.range_edited)
        self.slider(right, 'degree', _('Stopień maski klasycznej'), 1, 5)

        self.expander = Gtk.Expander(label=_('2. Maska koloru (opcjonalnie)'))
        color_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.expander.add(color_box)
        right.pack_start(self.expander, False, False, 0)
        self.check(color_box, 'color_enabled', _('Włącz maskę koloru (część wspólna)'))
        self.choice(color_box, 'color_space', COLOR_SPACES, self.changed)
        self.controls['color_space'].set_tooltip_text(
            _('Odcień porównuje sam kolor niezależnie od jasności i pomija szarości; dobry dla nieba i skóry.'))
        color_row = Gtk.Box(spacing=8)
        self.color = Gtk.ColorButton()
        self.color.set_title(_('Kolor maski'))
        self.color.set_use_alpha(False)
        self.color.connect('color-set', self.changed)
        color_row.pack_start(self.color, False, False, 0)
        self.color_picker = Gtk.ToggleButton(label=_('Pobierz ze zdjęcia'))
        self.color_picker.connect('toggled', self.picker_toggled, 'color')
        color_row.pack_start(self.color_picker, True, True, 0)
        color_box.pack_start(color_row, False, False, 0)
        self.slider(color_box, 'tolerance', _('Tolerancja koloru'))
        self.slider(color_box, 'color_softness', _('Łagodność koloru'))

        self.heading(right, _('3. Dopracowanie maski'))
        self.slider(right, 'contrast', _('Kontrast maski'))
        self.slider(right, 'blur', _('Rozmycie maski (px)'), 0, MAX_BLUR, 0.5)
        self.check(right, 'invert', _('Odwróć maskę'))

        self.heading(right, _('4. Źródło i wynik'))
        self.choice(right, 'source', SOURCES, self.source_changed)
        self.controls['source'].set_tooltip_text(
            _('Widoczny obraz liczy maskę z połączonego widoku wszystkich warstw zamiast z jednej warstwy.'))
        self.check(right, 'selection', _('Ogranicz do bieżącego zaznaczenia'))
        self.controls['selection'].set_tooltip_text(
            _('Brak zaznaczenia oznacza całą warstwę. Odwrócenie maski odbywa się przed ograniczeniem do zaznaczenia.'))
        self.output = _combo(OUTPUTS)
        self.name = Gtk.Entry()
        if not self.edit:
            self.output.set_active_id(self.config.get_property('output'))
            self.output.set_tooltip_text(_('Nowa warstwa to kopia zdjęcia z maską. Istniejąca maska kopii jest mnożona przez nową. Maska aktywnej warstwy wymaga warstwy bez maski.'))
            right.pack_start(self.output, False, False, 0)
            self.name.set_text(self.config.get_property('name') or 'Zetmar Maski')
            self.name.set_placeholder_text(_('Nazwa wyniku'))
            right.pack_start(self.name, False, False, 0)
        note = Gtk.Label(label=_('Maska jest przeliczana w miejscu; poprzedni stan przywrócisz przez Cofnij.') if self.edit
                         else _('Na nowej warstwie użyj np. Ekspozycji lub Krzywych.'), xalign=0)
        note.set_line_wrap(True)
        note.set_max_width_chars(38)
        right.pack_start(note, False, False, 0)
        row = Gtk.Box(spacing=8)
        for label, save in [(_('Wczytaj preset…'), False), (_('Zapisz preset…'), True)]:
            button = Gtk.Button(label=label)
            button.connect('clicked', self.preset_file, save)
            row.pack_start(button, True, True, 0)
        right.pack_start(row, False, False, 0)
        self.status = Gtk.Label(xalign=0)
        self.status.set_line_wrap(True)
        right.pack_start(self.status, False, False, 0)
        return scroll

    @staticmethod
    def heading(box, text):
        label = Gtk.Label(xalign=0)
        label.set_markup(f'<b>{GLib.markup_escape_text(text)}</b>')
        label.set_margin_top(6)
        box.pack_start(label, False, False, 0)

    def slider(self, box, key, text, low=0, high=100, step=1):
        box.pack_start(Gtk.Label(label=text, xalign=0), False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
        scale.set_digits(0 if step >= 1 else 1)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.connect('value-changed', self.changed)
        self.controls[key] = scale
        box.pack_start(scale, False, False, 0)
        return scale

    def check(self, box, key, text):
        widget = Gtk.CheckButton(label=text)
        widget.connect('toggled', self.changed)
        self.controls[key] = widget
        box.pack_start(widget, False, False, 0)

    def choice(self, box, key, items, handler):
        combo = _combo(items)
        combo.connect('changed', handler)
        self.controls[key] = combo
        box.pack_start(combo, False, False, 0)

    # ---- settings -----------------------------------------------------
    def settings(self):
        values = {}
        for key, widget in self.controls.items():
            if isinstance(widget, Gtk.CheckButton):
                values[key] = widget.get_active()
            elif isinstance(widget, Gtk.ComboBoxText):
                values[key] = widget.get_active_id()
            elif key == 'degree':
                values[key] = int(round(widget.get_value()))
            elif key == 'blur':
                values[key] = round(widget.get_value(), 1)
            else:
                values[key] = widget.get_value() / 100
        color = self.color.get_rgba()
        return Settings(**values, red=color.red, green=color.green, blue=color.blue)

    def set_settings(self, settings):
        self.loading = True
        for key, widget in self.controls.items():
            value = getattr(settings, key)
            if isinstance(widget, Gtk.CheckButton):
                widget.set_active(value)
            elif isinstance(widget, Gtk.ComboBoxText):
                widget.set_active_id(value)
            elif key in ('degree', 'blur'):
                widget.set_value(value)
            else:
                widget.set_value(value * 100)
        color = Gdk.RGBA()
        color.red, color.green, color.blue, color.alpha = settings.red, settings.green, settings.blue, 1.
        self.color.set_rgba(color)
        self.expander.set_expanded(settings.color_enabled)
        self.loading = False
        self.update_sensitivity()
        self.changed()

    def update_sensitivity(self):
        ranged = self.controls['tone'].get_active_id() == 'range'
        for key in RANGE_KEYS:
            self.controls[key].set_sensitive(ranged)
        self.preset.set_sensitive(ranged)
        self.controls['degree'].set_sensitive(not ranged)

    # ---- preview ------------------------------------------------------
    def load_preview(self, source):
        self.rgba, self.selection, self.w, self.h, self.scale = preview(self.image, self.layer, source, self.size)
        px = array('H')
        px.frombytes(bytes(self.rgba))
        self.px = px
        r, g, b, a = px[0::4], px[1::4], px[2::4], px[3::4]
        if min(a) == 65535:
            self.base = tuple(bytes(map(rshift, c, repeat(8))) for c in (r, g, b))
        else:
            # Composite partial transparency over a checkerboard, once per preview.
            w = self.w
            alpha = list(map(truediv, a, repeat(65535.0)))
            checker = [.25 if ((i % w) // 12 + (i // w) // 12) % 2 else .4 for i in range(len(alpha))]
            background = list(map(mul, checker, map(sub, repeat(1.0), alpha)))
            self.base = tuple(_bytes255(map(add, map(mul, map(truediv, c, repeat(65535.0)), alpha), background))
                              for c in (r, g, b))
        self.hist = histogram(px)
        name = _('Widoczny obraz') if source == 'visible' else self.layer.get_name()
        self.source_label.set_text(_('Źródło: {name}\nPodgląd {w} × {h} px · wynik w pełnej rozdzielczości').format(
            name=name, w=self.w, h=self.h))

    def render(self):
        self.pending = 0
        if self.closed:
            return False
        try:
            settings = self.settings()
            mask = array('f', bytes(preview_mask(settings, self.rgba, self.selection, self.w, self.h, self.scale)))
            mode = self.view.get_active()
            n = len(mask)
            rgb = bytearray(3 * n)
            if mode == 0:
                gray = _bytes255(mask)
                channels = (gray, gray, gray)
            elif mode == 1:
                red, green, blue = self.base
                opacity = list(map(mul, mask, repeat(.6)))
                keep = list(map(sub, repeat(1.0), opacity))
                channels = (bytes(map(round, map(add, map(mul, red, keep), map(mul, opacity, repeat(255.0))))),
                            bytes(map(round, map(mul, green, keep))), bytes(map(round, map(mul, blue, keep))))
            else:
                channels = self.base
            for i, channel in enumerate(channels):
                rgb[i::3] = channel
            pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(rgb)), GdkPixbuf.Colorspace.RGB,
                                                    False, 8, self.w, self.h, self.w * 3)
            self.picture.set_from_pixbuf(pixbuf)
            self.current = settings
            self.status.set_text(_('Średnie pokrycie maski: {value}%').format(value=f'{sum(mask) / n * 100:.1f}'))
            self.win.set_response_sensitive(Gtk.ResponseType.OK, True)
        except Exception as exc:  # noqa: BLE001 - shown in the panel
            self.current = None
            self.status.set_text(str(exc))
            self.win.set_response_sensitive(Gtk.ResponseType.OK, False)
        self.hist_area.queue_draw()
        return False

    def draw_histogram(self, area, cr):
        width, height = area.get_allocated_width(), area.get_allocated_height()
        cr.set_source_rgb(.13, .13, .13)
        cr.rectangle(0, 0, width, height)
        cr.fill()
        peak = max(self.hist) or 1
        bar = width / len(self.hist)
        cr.set_source_rgb(.62, .62, .62)
        for i, count in enumerate(self.hist):
            h = (height - 4) * math.sqrt(count / peak)
            cr.rectangle(i * bar, height - h, bar + .5, h)
        cr.fill()
        s = self.current
        if s is None:
            return False
        lut = tone_lut(s.tone, s.degree, s.low, s.high, s.feather)
        cr.set_source_rgb(1, .32, .26)
        cr.set_line_width(2)
        for i in range(129):
            x = i / 128
            v = lut[round(x * 65535)]
            if s.invert and not s.color_enabled:
                v = 1 - v
            (cr.move_to if i == 0 else cr.line_to)(x * width, 2 + (height - 4) * (1 - v))
        cr.stroke()
        return False

    # ---- events -------------------------------------------------------
    def changed(self, *args):
        if self.loading or self.closed:
            return
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(120, self.render)

    def range_edited(self, *args):
        if not self.loading and not self.closed and self.preset.get_active() != 0:
            self.preset.set_active(0)

    def tone_changed(self, *args):
        self.update_sensitivity()
        self.changed()

    def source_changed(self, widget):
        if self.loading or self.closed:
            return
        try:
            self.load_preview(widget.get_active_id())
        except Exception as exc:  # noqa: BLE001 - shown in the panel
            self.status.set_text(str(exc))
        self.changed()

    def choose_preset(self, widget):
        value = PRESETS.get(widget.get_active_id())
        if value:
            self.loading = True
            for key, v in zip(RANGE_KEYS, value):
                self.controls[key].set_value(v * 100)
            self.loading = False
            self.changed()

    def picker_toggled(self, widget, kind):
        if self.loading:
            return
        active = widget.get_active()
        other = self.color_picker if kind == 'tone' else self.tone_picker
        if active and other.get_active():
            self.loading = True
            other.set_active(False)
            self.loading = False
        self.pick = kind if active else None
        if active:
            self.view.set_active(2)
        self.hint.set_text(_('Kliknij kolor na zdjęciu w podglądzie.') if self.pick == 'color' else
                           _('Kliknij na zdjęciu obszar, którego jasność ma objąć maska.') if self.pick == 'tone'
                           else _(HINT))

    def clicked(self, widget, event):
        if not self.pick or event.button != 1:
            return False
        allocation = widget.get_allocation()
        x = int(event.x - (allocation.width - self.w) / 2)
        y = int(event.y - (allocation.height - self.h) / 2)
        if not 0 <= x < self.w or not 0 <= y < self.h:
            return False
        self.pick_at(x, y)
        return True

    def pick_at(self, x, y):
        i = (y * self.w + x) * 4
        r, g, b = self.px[i:i + 3]
        if self.pick == 'color':
            color = Gdk.RGBA()
            color.red, color.green, color.blue, color.alpha = r / 65535, g / 65535, b / 65535, 1.
            self.color.set_rgba(color)
            self.controls['color_enabled'].set_active(True)
            self.expander.set_expanded(True)
            self.color_picker.set_active(False)
        else:
            value = luma(r, g, b)
            self.loading = True
            self.controls['tone'].set_active_id('range')
            self.controls['low'].set_value(max(0., value - .1) * 100)
            self.controls['high'].set_value(min(1., value + .1) * 100)
            self.preset.set_active(0)
            self.loading = False
            self.update_sensitivity()
            self.tone_picker.set_active(False)
        self.view.set_active(1)
        self.changed()

    def validate_response(self, win, response):
        if response == Gtk.ResponseType.OK:
            try:
                self.settings()
            except ValueError as exc:
                self.status.set_text(str(exc))
                win.stop_emission_by_name('response')

    def preset_file(self, button, save):
        chooser = Gtk.FileChooserDialog(title=_('Zapisz preset') if save else _('Wczytaj preset'), transient_for=self.win,
                                        action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        chooser.add_buttons(_('Anuluj'), Gtk.ResponseType.CANCEL, _('Zapisz') if save else _('Wczytaj'), Gtk.ResponseType.OK)
        chooser.set_do_overwrite_confirmation(True)
        if save:
            chooser.set_current_name('maska.zmask.json')
        file_filter = Gtk.FileFilter()
        file_filter.set_name(_('Presety masek (*.json)'))
        file_filter.add_pattern('*.json')
        chooser.add_filter(file_filter)
        try:
            if chooser.run() == Gtk.ResponseType.OK:
                path = Path(chooser.get_filename())
                if save:
                    path.write_text(dumps(self.settings()), encoding='utf-8')
                else:
                    with path.open('r', encoding='utf-8-sig') as stream:
                        settings = loads(stream.read(16385))
                    if settings.source != self.controls['source'].get_active_id():
                        self.load_preview(settings.source)
                    self.set_settings(settings)
        except (OSError, ValueError) as exc:
            self.status.set_text(str(exc))
        finally:
            chooser.destroy()

    def run(self):
        try:
            if self.win.run() != Gtk.ResponseType.OK:
                return False
            for key, value in self.settings().as_dict().items():
                self.config.set_property(key.replace('_', '-'), value)
            if not self.edit:
                self.config.set_property('output', self.output.get_active_id())
                self.config.set_property('name', self.name.get_text().strip() or 'Zetmar Maski')
            return True
        finally:
            # Destroying the widgets emits change signals; ignore them from now on.
            self.closed = True
            if self.pending:
                GLib.source_remove(self.pending)
                self.pending = 0
            self.win.destroy()


class ProgressWindow:
    """Small window with a progress bar and Cancel, kept responsive between strips."""

    def __init__(self):
        _init_ui()
        self.cancelled = False
        self.win = Gtk.Window(title='Zetmar Maski')
        self.win.set_default_size(380, -1)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_keep_above(True)
        self.win.connect('delete-event', self._delete)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(16)
        box.pack_start(Gtk.Label(label=_('Obliczanie maski w pełnej rozdzielczości…'), xalign=0), False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=True)
        box.pack_start(self.bar, False, False, 0)
        button = Gtk.Button(label=_('Anuluj'))
        button.connect('clicked', self.cancel)
        button.set_halign(Gtk.Align.END)
        box.pack_start(button, False, False, 0)
        self.win.add(box)
        self.win.show_all()
        self.pump()

    @staticmethod
    def pump():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

    def _delete(self, *args):
        self.cancel()
        return True

    def cancel(self, *args):
        self.cancelled = True

    def update(self, fraction):
        self.bar.set_fraction(min(1., max(0., fraction)))
        self.pump()
        return not self.cancelled

    def close(self):
        self.win.destroy()
        self.pump()


def dialog(image, layer, config, initial=None, edit=False):
    return Panel(image, layer, config, initial, edit).run()
