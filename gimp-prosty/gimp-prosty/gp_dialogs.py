"""Dialogs of the functions added in 1.1 and of batch processing (mixed into the panel)."""
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

import gp_layout
from gp_features import (POSITIONS, PRESETS, add_watermark, adjust_colors, blur, crop_to_selection,
                         remove_background, require_color, selection_bounds, straighten)
from gp_ops import (EXPORT_FORMATS, MAX_SIDE, OUT_SUBDIR, batch_files, batch_process, default_stem, export_preset,
                    format_for, read_prefs, save_prefs, source_file, with_extension)
from gp_text import UserMessage, _, t, tool_label


class FeatureDialogs:
    # building blocks
    def slider(self, box, text, low, high, value, step=1, digits=0):
        self.label(box, text)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
        scale.set_digits(digits)
        scale.set_value(value)
        scale.set_size_request(340, -1)
        if low < 0:
            scale.add_mark(0, Gtk.PositionType.BOTTOM, None)
        box.add(scale)
        return scale

    def accept(self, dialog, read):
        """Run `dialog`; return read() when accepted, else None. The dialog is always closed."""
        try:
            dialog.show_all()
            return read() if dialog.run() == Gtk.ResponseType.OK else None
        finally:
            dialog.destroy()

    def combo_of(self, box, text, items, active):
        self.label(box, text)
        combo = Gtk.ComboBoxText()
        for key, label in items:
            combo.append(key, label)
        combo.set_active_id(active)
        box.add(combo)
        return combo

    # picture
    def straighten_dialog(self):
        image = self.require_image()
        dialog, box, _ok = self.dialog(t('straighten').rstrip('…'), _('_OK'))
        angle = self.slider(box, t('angle'), -180, 180, 0, 0.1, 1)
        trim = Gtk.CheckButton(label=t('trim_corners'), active=True)
        box.add(trim)
        choice = self.accept(dialog, lambda: (angle.get_value(), trim.get_active()))
        if choice and choice[0]:
            self.edit(lambda img: straighten(img, *choice), image)

    def crop_selection(self):
        self.edit(crop_to_selection)

    def colors_dialog(self):
        layer = self.selected_layer(self.require_image())
        require_color(layer)
        dialog, box, _ok = self.dialog(t('colors_dialog').rstrip('…'), _('_OK'))
        saturation = self.slider(box, t('saturation'), -100, 100, 0)
        warmth = self.slider(box, t('warmth'), -100, 100, 0)
        choice = self.accept(dialog, lambda: (saturation.get_value(), warmth.get_value()))
        if choice and any(choice):
            self.edit(lambda img: adjust_colors(layer, *choice))

    def blur_dialog(self):
        layer = self.selected_layer(self.require_image())
        dialog, box, _ok = self.dialog(t('blur'), _('_OK'))
        radius = self.slider(box, t('radius'), 0.5, 50, 4, 0.5, 1)
        value = self.accept(dialog, radius.get_value)
        if value:
            self.edit(lambda img: blur(layer, value))

    # extras
    def background_dialog(self):
        image = self.require_image()
        layer = self.selected_layer(image)
        selection_bounds(image)
        dialog, box, _ok = self.dialog(t('background_button').rstrip('…'), _('_OK'))
        self.label(box, t('background_hint'))
        remove = Gtk.RadioButton.new_with_label(None, t('remove_selected'))
        keep = Gtk.RadioButton.new_with_label_from_widget(remove, t('keep_selected'))
        box.add(remove)
        box.add(keep)
        feather = self.slider(box, t('feather'), 0, 50, 1)
        choice = self.accept(dialog, lambda: (keep.get_active(), feather.get_value()))
        if choice:
            self.edit(lambda img: remove_background(img, layer, *choice))
            self.set_status(t('background_done'))

    def watermark_settings(self):
        settings = read_prefs().get('watermark')
        if isinstance(settings, dict) and (settings.get('text') or settings.get('logo')):
            return settings
        return None

    def watermark_dialog(self):
        image = self.require_image()
        old = self.watermark_settings() or {}
        dialog, box, _ok = self.dialog(t('watermark_button').rstrip('…'), _('_OK'))
        self.label(box, t('watermark_text'))
        text = Gtk.Entry(text=old.get('text', ''), activates_default=True)
        box.add(text)
        self.label(box, t('watermark_logo'))
        logo = Gtk.FileChooserButton(title=t('watermark_logo'), action=Gtk.FileChooserAction.OPEN)
        if old.get('logo') and Path(old['logo']).is_file():
            logo.set_filename(old['logo'])
        box.add(logo)
        clear = Gtk.Button(label=t('watermark_clear'))
        clear.connect('clicked', lambda *args: logo.unselect_all())
        box.add(clear)
        position = self.combo_of(box, t('position'), [(p, t('pos_' + p)) for p in POSITIONS],
                                 old.get('position', 'br'))
        color = self.combo_of(box, t('text_color'), [(c, t(c)) for c in ('white', 'black')],
                              old.get('color', 'white'))
        size = self.slider(box, t('size_percent'), 3, 100, old.get('size', 25))
        opacity = self.slider(box, t('opacity'), 5, 100, old.get('opacity', 60))
        options = self.accept(dialog, lambda: {
            'text': text.get_text(), 'logo': logo.get_filename() or '', 'position': position.get_active_id(),
            'color': color.get_active_id(), 'size': size.get_value(), 'opacity': opacity.get_value()})
        if options:
            self.edit(lambda img: add_watermark(img, options) is None, image)
            save_prefs(watermark=options)

    def preset_dialog(self):
        image = self.require_image()
        dialog, box, _ok = self.dialog(t('preset_button').rstrip('…'), _('_Export'))
        last = read_prefs().get('preset')
        preset = self.combo_of(box, t('preset_button').rstrip('…'), [(key, t('preset_' + key)) for key in PRESETS],
                               last if last in PRESETS else 'instagram')
        strip = Gtk.CheckButton(label=t('strip'), active=True)
        box.add(strip)
        self.label(box, t('preset_note'))
        choice = self.accept(dialog, lambda: (preset.get_active_id(), strip.get_active()))
        if not choice:
            return
        key, clean = choice
        save_prefs(preset=key)
        fmt = PRESETS[key][2]
        chooser = self.file_chooser(_('Export Image'), Gtk.FileChooserAction.SAVE, _('_Export'))
        chooser.set_do_overwrite_confirmation(True)
        source = source_file(image)
        if source and source.parent.is_dir():
            chooser.set_current_folder(str(source.parent))
        chooser.set_current_name(f'{default_stem(image)}-{key}.{fmt}')
        filename = self.run_chooser(chooser)
        if not filename:
            return
        if format_for(filename) != fmt:
            filename = with_extension(filename, fmt)
            if Path(filename).exists() and not self.confirm(t('overwrite', Path(filename).name)):
                return
        export_preset(image, key, filename, clean)
        self.set_status(t('exported', filename))

    # layout
    def choose_tools(self):
        layout = self.require_layout()
        current = set(gp_layout.selected_tools(self.profile))
        dialog, box, _ok = self.dialog(t('tools_title'), _('_OK'))
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_size_request(620, 440)
        grid = Gtk.Grid(column_spacing=18, row_spacing=4, column_homogeneous=True)
        checks = {}
        for index, name in enumerate(gp_layout.ALL_TOOLS):
            checks[name] = Gtk.CheckButton(label=tool_label(name), active=name in current)
            grid.attach(checks[name], index % 2, index // 2, 1, 1)
        scroller.add(grid)
        box.add(scroller)
        recommended = Gtk.Button(label=t('tools_recommended'))
        recommended.connect('clicked', lambda *args: [check.set_active(name in gp_layout.DEFAULT_TOOLS)
                                                       for name, check in checks.items()])
        box.add(recommended)
        tools = self.accept(dialog, lambda: [name for name, check in checks.items() if check.get_active()])
        if tools is None or layout is None:
            return
        if not tools:
            raise UserMessage(t('tools_none'))
        self.request_layout('simple', tools=tools)

    def repair_layout(self):
        self.require_layout()
        if self.confirm(t('repair_confirm')):
            self.request_layout('default')

    # many images at once
    def batch(self):
        dialog, box, start = self.dialog(t('batch_title'), t('start'))
        box.set_size_request(460, -1)
        self.label(box, t('batch_source'))
        source = Gtk.FileChooserButton(title=t('batch_source'), action=Gtk.FileChooserAction.SELECT_FOLDER)
        current = source_file(self.image) if self.image and self.image.is_valid() else None
        if current and current.parent.is_dir():
            source.set_current_folder(str(current.parent))
        box.add(source)
        self.label(box, t('batch_target', OUT_SUBDIR))
        target = Gtk.FileChooserButton(title=_('Folder'), action=Gtk.FileChooserAction.SELECT_FOLDER)
        box.add(target)
        self.label(box, t('batch_long_side'))
        long_side = Gtk.SpinButton.new_with_range(0, MAX_SIDE, 10)
        long_side.set_value(1920)
        box.add(long_side)
        self.label(box, t('name_pattern'))
        pattern = Gtk.Entry(text='{name}', activates_default=True)
        box.add(pattern)
        strip = Gtk.CheckButton(label=t('strip'), active=read_prefs().get('strip') is True)
        box.add(strip)
        watermark = Gtk.CheckButton(label=t('batch_watermark'))
        watermark.set_sensitive(bool(self.watermark_settings()))
        box.add(watermark)
        grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        kind = Gtk.ComboBoxText()
        for key, (label, _proc, _suffixes) in EXPORT_FORMATS.items():
            kind.append(key, label)
        kind.set_active_id(self.export_format or 'jpg')
        quality = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
        quality.set_digits(0)
        quality.set_value(self.quality)
        quality.set_hexpand(True)
        grid.attach(Gtk.Label(label=_('File Type:'), xalign=1), 0, 0, 1, 1)
        grid.attach(kind, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=_('Quality'), xalign=1), 0, 1, 1, 1)
        grid.attach(quality, 1, 1, 1, 1)
        box.add(grid)
        self.label(box, t('batch_note'))
        progress = Gtk.ProgressBar(show_text=True)
        box.add(progress)
        report = self.label(box, '')
        report.set_selectable(True)
        state = {'running': False, 'cancel': False, 'close': False}

        def on_response(_dialog, response):
            if state['running'] and response != Gtk.ResponseType.OK:
                state['cancel'] = True
                state['close'] = response in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT)
        dialog.connect('response', on_response)
        dialog.connect('delete-event', lambda *args: state['running'])  # never destroy while working
        dialog.show_all()

        def on_progress(index, total, path):
            progress.set_fraction(index / total)
            progress.set_text(f'{index + 1} / {total}: {Path(path).name}')
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)

        try:
            while not state['close'] and dialog.run() == Gtk.ResponseType.OK:
                folder = source.get_filename()
                if not folder:
                    report.set_text(t('batch_choose_folder'))
                    continue
                out_dir = Path(target.get_filename() or Path(folder) / OUT_SUBDIR)
                fmt, level = kind.get_active_id(), int(quality.get_value())
                self.export_format, self.quality = fmt, level
                save_prefs(strip=strip.get_active())
                try:
                    files = batch_files(folder)
                    if not files:
                        report.set_text(t('batch_empty'))
                        continue
                    state.update(running=True, cancel=False)
                    start.set_sensitive(False)
                    done, errors = batch_process(
                        files, out_dir, fmt, level, long_side.get_value_as_int(), on_progress,
                        lambda: state['cancel'], pattern=pattern.get_text(), strip=strip.get_active(),
                        watermark=self.watermark_settings() if watermark.get_active() else None)
                except UserMessage as exc:  # unreadable or unwritable folder: say so, keep the window usable
                    report.set_text(str(exc))
                    continue
                finally:
                    state['running'] = False
                    start.set_sensitive(True)
                progress.set_fraction((done + len(errors)) / len(files))
                progress.set_text(f'{done + len(errors)} / {len(files)}')
                summary = t('batch_done', done, len(errors), out_dir)
                if errors:
                    summary += '\n' + '\n'.join(errors[:5]) + ('\n…' if len(errors) > 5 else '')
                report.set_text(summary)
                self.set_status(summary, error=bool(errors))
        finally:
            dialog.destroy()
