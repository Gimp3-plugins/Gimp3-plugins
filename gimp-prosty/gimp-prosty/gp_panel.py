"""The panel window."""
import os
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, GimpUi, Gtk, GLib, Gio

import gp_layout
from gp_dialogs import FeatureDialogs
from gp_ops import *  # noqa: F401,F403
from gp_text import NATIVE_NAMES, TITLE, UserMessage, _, languages, set_language, t

POLL_SECONDS = 1


class SimplePanel(FeatureDialogs):
    def __init__(self):
        self.language = load_language_preference()
        set_language(self.language)
        self.image = None
        self.images = []
        self.signature = None
        self.busy = False
        self.export_format = None  # remembered between exports in this session
        self.quality = 90
        self.profile = Path(Gimp.directory())
        self.layout = gp_layout if os.name == 'nt' else None  # switching layouts needs Windows
        if self.layout is not None:
            try:
                self.layout.ensure_helper(self.profile)
            except Exception:
                pass
        self.window = Gtk.Window(title=TITLE)
        self.window.set_default_size(400, 720)
        GimpUi.window_set_transient(self.window)
        self.window.connect('destroy', self.on_destroy)
        self.poll_id = GLib.timeout_add_seconds(POLL_SECONDS, self.poll)
        self.build()

    def on_destroy(self, *args):
        if self.poll_id:
            GLib.source_remove(self.poll_id)
            self.poll_id = None
        Gtk.main_quit()

    # building blocks
    def build(self):
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
        scroller.add(root)
        self.window.add(scroller)
        title = Gtk.Label(xalign=0)
        title.set_markup('<span size="x-large" weight="bold">GIMP Prosty</span>')
        root.pack_start(title, False, False, 0)
        lang = Gtk.ComboBoxText()
        lang.append('auto', _('System Language'))
        for code in languages():
            lang.append(code, NATIVE_NAMES.get(code, code))
        lang.set_active_id(self.language)
        lang.set_tooltip_text(t('panel_language'))
        lang.connect('changed', self.change_language)
        root.pack_start(lang, False, False, 0)

        self.heading(root, _('Images'))
        self.button(root, _('Open Image') + '…', self.open_image)
        self.combo = Gtk.ComboBoxText()
        self.combo.set_tooltip_text(_('Image'))
        self.combo.connect('changed', self.select_image)
        root.pack_start(self.combo, False, False, 0)
        self.info = self.label(root, '')

        self.actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.pack_start(self.actions, False, False, 0)
        self.heading(self.actions, _('Image'))
        self.button(self.actions, _('Scale Image') + '…', self.resize)
        row = Gtk.Box(spacing=8, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.button(row, _('Rotate 90° counter-clock_wise', 'image-action'),
                    lambda: self.edit(lambda image: image.rotate(Gimp.RotationType.DEGREES270)))
        self.button(row, _('Rotate 90° _clockwise', 'image-action'),
                    lambda: self.edit(lambda image: image.rotate(Gimp.RotationType.DEGREES90)))
        row = Gtk.Box(spacing=8, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.button(row, _('Flip _Horizontally', 'image-action'),
                    lambda: self.edit(lambda image: image.flip(Gimp.OrientationType.HORIZONTAL)))
        self.button(row, t('flip_vertical'),
                    lambda: self.edit(lambda image: image.flip(Gimp.OrientationType.VERTICAL)))
        self.button(self.actions, t('straighten'), self.straighten_dialog)

        self.heading(self.actions, _('Crop') + ' · ' + _('Aspect Ratio'))
        row = Gtk.Box(spacing=6, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.ratio_buttons = []
        for a, b in RATIOS:
            button = self.button(row, f'{a}:{b}', lambda a=a, b=b: self.crop_to(a, b))
            self.ratio_buttons.append((button, a, b))
        self.swap = Gtk.CheckButton(label=t('swap_ratio'))
        self.swap.connect('toggled', self.update_ratio_labels)
        self.actions.pack_start(self.swap, False, False, 0)

        self.button(self.actions, t('crop_selection'), self.crop_selection)

        self.heading(self.actions, _('_Colors', 'context-action'))
        self.button(self.actions, _('Automatic contrast enhancement', 'drawable-action'), self.auto_contrast)
        self.button(self.actions, _('Brightness-Contrast') + '…', self.brightness_contrast)
        row = Gtk.Box(spacing=8, homogeneous=True)
        self.actions.pack_start(row, False, False, 0)
        self.button(row, t('black_white'), self.black_white)
        self.button(row, t('sharpen'), self.sharpen)
        self.button(self.actions, t('colors_dialog'), self.colors_dialog)
        self.button(self.actions, t('blur_button'), self.blur_dialog)

        self.heading(self.actions, t('extras'))
        self.button(self.actions, t('background_button'), self.background_dialog)
        self.button(self.actions, t('watermark_button'), self.watermark_dialog)

        self.heading(self.actions, _('Save Image'))
        self.button(self.actions, _('Save Image') + ' (XCF)…', lambda: self.save(False))
        self.button(self.actions, _('Export Image') + ' (PNG / JPG / WebP)…', lambda: self.save(True))
        self.button(self.actions, t('preset_button'), self.preset_dialog)

        self.heading(root, t('batch_heading'))
        self.button(root, t('batch_button'), self.batch)
        self.heading(root, _('Interface'))
        self.mode_label = self.label(root, '')
        self.mode_button = self.button(root, '', self.toggle_mode)
        self.mode_widgets = [self.mode_button,
                             self.button(root, t('tools_button'), self.choose_tools),
                             self.button(root, t('repair_button'), self.repair_layout)]
        self.autostart = Gtk.CheckButton(label=t('autostart'))
        self.autostart.set_active(autostart_enabled())
        self.autostart.connect('toggled', self.toggle_autostart)
        root.pack_start(self.autostart, False, False, 0)

        tips = Gtk.Expander(label=_('Help'))
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        self.label(content, t('help'))
        tips.add(content)
        root.pack_start(tips, False, False, 0)
        self.status = self.label(root, t('select_image'))
        self.status.set_selectable(True)
        self.refresh()
        self.window.show_all()
        self.update_mode()
        self.window.present()

    def heading(self, parent, text):
        widget = Gtk.Label(xalign=0, margin_top=6)
        widget.set_markup('<b>' + GLib.markup_escape_text(text) + '</b>')
        parent.pack_start(widget, False, False, 0)
        return widget

    def label(self, parent, text):
        widget = Gtk.Label(label=text, xalign=0)
        widget.set_line_wrap(True)
        parent.pack_start(widget, False, False, 0)
        return widget

    def button(self, parent, text, callback):
        button = Gtk.Button(label=text)
        button.set_size_request(-1, 40)
        button.connect('clicked', lambda *args: self.guard(callback))
        parent.pack_start(button, True, True, 0)
        return button

    def set_status(self, text, error=False):
        self.status.set_markup(('<span foreground="#c01c28">⚠ {}</span>' if error else '{}')
                               .format(GLib.markup_escape_text(text)))

    def guard(self, callback):
        """Run a button action; show problems in the status line instead of losing them."""
        self.busy = True
        try:
            callback()
        except UserMessage as exc:
            self.set_status(str(exc), error=True)
        except GLib.Error as exc:
            self.set_status(t('failed', exc.message), error=True)
        except Exception as exc:
            self.set_status(t('failed', exc), error=True)
        finally:
            self.busy = False

    def change_language(self, combo):
        self.language = combo.get_active_id() or 'auto'
        set_language(self.language)
        save_prefs(language=self.language)
        self.window.remove(self.window.get_child())
        self.build()

    # image list
    def current_signature(self):
        return [(image.get_id(), image.get_name(), image.get_width(), image.get_height(), image.is_dirty())
                for image in Gimp.get_images()]

    def poll(self):
        """Keep the image list in sync with GIMP (images opened, closed, renamed or resized there)."""
        if not self.busy:
            try:
                if self.current_signature() != self.signature:
                    self.refresh()
            except Exception:
                pass  # GIMP may be closing; the next tick will try again
        return GLib.SOURCE_CONTINUE

    def refresh(self):
        previous = self.image.get_id() if self.image and self.image.is_valid() else None
        self.images = Gimp.get_images()
        self.signature = self.current_signature()
        self.combo.remove_all()
        selected = 0
        for index, image in enumerate(self.images):
            self.combo.append_text(image.get_name() + (' *' if image.is_dirty() else ''))
            if image.get_id() == previous:
                selected = index
        self.combo.set_active(selected if self.images else -1)
        self.select_image()

    def select_image(self, *args):
        index = self.combo.get_active()
        image = self.images[index] if 0 <= index < len(self.images) else None
        self.image = image if image is not None and image.is_valid() else None
        self.actions.set_sensitive(self.image is not None)
        if self.image:  # name it clearly: GIMP does not tell plug-ins which image its window shows
            text = t('selected', self.image.get_name(), self.image.get_width(), self.image.get_height())
            self.info.set_markup('<b>' + GLib.markup_escape_text(text) + '</b>')
        else:
            self.info.set_text(_('Image') + ': —')

    def require_image(self):
        if self.image is None:
            raise UserMessage(t('no_image'))
        if not self.image.is_valid():
            self.refresh()
            raise UserMessage(t('image_closed'))
        return self.image

    def selected_layer(self, image):
        layers = image.get_selected_layers()
        if len(layers) != 1 or layers[0].is_group():
            raise UserMessage(t('one_layer'))
        return layers[0]

    # actions
    # dialogs
    def dialog(self, title, ok_label):
        dialog = Gtk.Dialog(title=title, transient_for=self.window, modal=True)
        dialog.add_button(_('_Cancel'), Gtk.ResponseType.CANCEL)
        ok = dialog.add_button(ok_label, Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_border_width(18)
        return dialog, box, ok

    def confirm(self, text):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.YES_NO, text=text)
        answer = dialog.run() == Gtk.ResponseType.YES
        dialog.destroy()
        return answer

    def file_chooser(self, title, action, accept):
        dialog = Gtk.FileChooserDialog(title=title, transient_for=self.window, action=action)
        dialog.add_buttons(_('_Cancel'), Gtk.ResponseType.CANCEL, accept, Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        return dialog

    def run_chooser(self, dialog):
        filename = dialog.get_filename() if dialog.run() == Gtk.ResponseType.OK else None
        dialog.destroy()
        return filename

    def choose_open(self):
        dialog = self.file_chooser(_('Open Image'), Gtk.FileChooserAction.OPEN, _('_Open'))
        images = Gtk.FileFilter()
        images.set_name(_('Images'))
        for suffix in IMAGE_SUFFIXES:
            images.add_pattern('*' + suffix)
            images.add_pattern('*' + suffix.upper())
        everything = Gtk.FileFilter()
        everything.set_name(_('All Files'))
        everything.add_pattern('*')
        dialog.add_filter(images)
        dialog.add_filter(everything)
        source = source_file(self.image) if self.image and self.image.is_valid() else None
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        return self.run_chooser(dialog)

    def choose_save(self, image):
        """XCF file name for `image`, or None when cancelled."""
        dialog = self.file_chooser(_('Save Image'), Gtk.FileChooserAction.SAVE, _('_Save'))
        dialog.set_do_overwrite_confirmation(True)
        xcf = image.get_xcf_file()
        xcf_path = Path(xcf.get_path()) if xcf is not None and xcf.get_path() else None
        source = xcf_path or source_file(image)
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        dialog.set_current_name((xcf_path.stem if xcf_path else default_stem(image)) + '.xcf')
        filename = self.run_chooser(dialog)
        if filename and not filename.lower().endswith('.xcf'):
            filename = with_extension(filename, 'xcf')
            if Path(filename).exists() and not self.confirm(t('overwrite', Path(filename).name)):
                return None
        return filename

    def choose_export(self, image):
        """(file name, format, quality) for exporting `image`, or None when cancelled."""
        source = source_file(image)
        fmt = self.export_format or (format_for(source.name) if source else None) or 'png'
        dialog = self.file_chooser(_('Export Image'), Gtk.FileChooserAction.SAVE, _('_Export'))
        dialog.set_do_overwrite_confirmation(True)
        if source and source.parent.is_dir():
            dialog.set_current_folder(str(source.parent))
        dialog.set_current_name(default_stem(image) + '.' + fmt)
        grid = Gtk.Grid(column_spacing=12, row_spacing=6, margin=6)
        kind = Gtk.ComboBoxText()
        for key, (label, _proc, _suffixes) in EXPORT_FORMATS.items():
            kind.append(key, label)
        kind.set_active_id(fmt)
        quality_label = Gtk.Label(label=_('Quality'), xalign=1)
        quality = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
        quality.set_digits(0)
        quality.set_value(self.quality)
        quality.set_hexpand(True)
        hint = Gtk.Label(label=t('quality_hint'), xalign=0)
        grid.attach(Gtk.Label(label=_('File Type:'), xalign=1), 0, 0, 1, 1)
        grid.attach(kind, 1, 0, 1, 1)
        grid.attach(quality_label, 0, 1, 1, 1)
        grid.attach(quality, 1, 1, 1, 1)
        grid.attach(hint, 1, 2, 1, 1)
        strip = Gtk.CheckButton(label=t('strip'), active=read_prefs().get('strip') is True)
        grid.attach(strip, 1, 3, 1, 1)

        def changed(*args):
            key = kind.get_active_id()
            name = dialog.get_current_name()
            if name:
                dialog.set_current_name(with_extension(name, key))
            for widget in (quality_label, quality, hint):
                widget.set_visible(key != 'png')
        kind.connect('changed', changed)
        grid.show_all()
        dialog.set_extra_widget(grid)
        changed()
        accepted = dialog.run() == Gtk.ResponseType.OK
        filename, key, level = dialog.get_filename(), kind.get_active_id(), int(quality.get_value())
        clean = strip.get_active()
        dialog.destroy()
        if not accepted or not filename:
            return None
        typed = format_for(filename)
        if typed is None:
            filename = with_extension(filename, key)
            if Path(filename).exists() and not self.confirm(t('overwrite', Path(filename).name)):
                return None
        else:
            key = typed
        self.export_format, self.quality = key, level
        save_prefs(strip=clean)
        return filename, key, level

    # actions
    def open_image(self):
        filename = self.choose_open()
        if not filename:
            return
        try:
            image = load_image(filename)
        except GLib.Error as exc:
            raise UserMessage(t('open_failed', exc.message))
        if not image:
            raise UserMessage(t('open_failed', filename))
        Gimp.Display.new(image)
        self.image = image
        self.refresh()
        self.set_status(t('opened', filename))

    def edit(self, callback, image=None):
        image = image if image is not None and image.is_valid() else self.require_image()
        image.undo_group_start()
        try:
            if callback(image) is False:
                raise UserMessage(t('failed', ''))
        finally:
            image.undo_group_end()
            Gimp.displays_flush()
        self.refresh()
        self.set_status(t('done_undo'))

    def resize(self):
        image = self.require_image()
        width, height = image.get_width(), image.get_height()
        dialog, box, ok = self.dialog(_('Scale Image'), _('Scale Image'))
        mode = Gtk.ComboBoxText()
        for key, text in (('long', t('long_side')), ('width', _('Width') + ' (px)'),
                          ('height', _('Height') + ' (px)'), ('percent', t('percent'))):
            mode.append(key, text)
        spin = Gtk.SpinButton.new_with_range(1, MAX_SIDE, 1)
        spin.set_activates_default(True)
        result = Gtk.Label(xalign=0)
        start = {'long': max(width, height), 'width': width, 'height': height, 'percent': 100}

        def update(*args):
            new_width, new_height = scaled_size(mode.get_active_id(), spin.get_value_as_int(), width, height)
            fits = max(new_width, new_height) <= MAX_SIDE
            result.set_text(t('result', new_width, new_height) if fits else t('too_big', MAX_SIDE))
            ok.set_sensitive(fits and (new_width, new_height) != (width, height))

        def mode_changed(*args):
            key = mode.get_active_id()
            spin.set_range(1, 1000 if key == 'percent' else MAX_SIDE)
            spin.set_value(start[key])
            update()

        def preset(key, value):
            mode.set_active_id(key)
            spin.set_value(value)
            update()
        mode.connect('changed', mode_changed)
        spin.connect('value-changed', update)
        box.add(mode)
        box.add(spin)
        self.label(box, t('presets'))
        row = Gtk.Box(spacing=6, homogeneous=True)
        for key, value in SCALE_PRESETS:
            button = Gtk.Button(label=f'{value} %' if key == 'percent' else f'{value} px')
            button.connect('clicked', lambda *args, key=key, value=value: preset(key, value))
            row.pack_start(button, True, True, 0)
        box.add(row)
        box.add(result)
        self.label(box, _('Keep the original aspect ratio'))
        mode.set_active_id('long')
        dialog.show_all()
        accepted = dialog.run() == Gtk.ResponseType.OK
        new_size = scaled_size(mode.get_active_id(), spin.get_value_as_int(), width, height)
        dialog.destroy()
        if accepted:
            self.apply_scale(*new_size)

    def apply_scale(self, new_width, new_height):
        if max(new_width, new_height) > MAX_SIDE:
            raise UserMessage(t('too_big', MAX_SIDE))
        self.edit(lambda image: image.scale(new_width, new_height))

    def update_ratio_labels(self, *args):
        for button, a, b in self.ratio_buttons:
            button.set_label(f'{b}:{a}' if self.swap.get_active() else f'{a}:{b}')

    def crop_to(self, a, b):
        image = self.require_image()
        if self.swap.get_active():
            a, b = b, a
        width, height = image.get_width(), image.get_height()
        new_width, new_height, x, y = aspect_crop(width, height, a, b)
        if (new_width, new_height) == (width, height):
            self.set_status(t('already_ratio'))
            return
        self.edit(lambda image: image.crop(new_width, new_height, x, y))

    def auto_contrast(self):
        layer = self.selected_layer(self.require_image())
        self.edit(lambda image: layer.levels_stretch())

    def brightness_contrast(self):
        layer = self.selected_layer(self.require_image())
        dialog, box, ok = self.dialog(_('Brightness-Contrast'), _('_OK'))
        sliders = []
        for text in (_('Brightness'), _('Contrast')):
            self.label(box, text)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -100, 100, 1)
            scale.set_digits(0)
            scale.set_value(0)
            scale.add_mark(0, Gtk.PositionType.BOTTOM, None)
            scale.set_size_request(320, -1)
            box.add(scale)
            sliders.append(scale)
        dialog.show_all()
        accepted = dialog.run() == Gtk.ResponseType.OK
        brightness, contrast = (slider.get_value() for slider in sliders)
        dialog.destroy()
        if accepted and (brightness or contrast):
            self.apply_brightness_contrast(brightness, contrast, layer)

    def apply_brightness_contrast(self, brightness, contrast, layer=None):
        layer = layer or self.selected_layer(self.require_image())
        self.edit(lambda image: layer.brightness_contrast(brightness / 100, contrast / 100))

    def black_white(self):
        layer = self.selected_layer(self.require_image())
        if layer.is_gray():
            raise UserMessage(t('already_gray'))
        if layer.is_indexed():
            raise UserMessage(t('needs_rgb'))
        self.edit(lambda image: layer.desaturate(Gimp.DesaturateMode.LUMINANCE))

    def sharpen(self):
        layer = self.selected_layer(self.require_image())
        if layer.is_indexed():
            raise UserMessage(t('needs_rgb'))

        def apply(image):
            unsharp = Gimp.DrawableFilter.new(layer, 'gegl:unsharp-mask', t('sharpen'))
            config = unsharp.get_config()
            config.set_property('std-dev', 1.5)
            config.set_property('scale', 0.6)
            unsharp.update()
            layer.merge_filter(unsharp)
        self.edit(apply)

    def save(self, export):
        image = self.require_image()
        if export:
            choice = self.choose_export(image)
            if not choice:
                return
            filename, fmt, quality = choice
            export_image(image, filename, fmt, quality, strip=read_prefs().get('strip') is True)
            self.set_status(t('exported', filename))
            return
        filename = self.choose_save(image)
        if not filename:
            return
        if not Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, Gio.File.new_for_path(filename)):
            raise UserMessage(t('failed', _('Save Image')))
        self.set_status(t('saved', filename))

    def toggle_autostart(self, check):
        save_prefs(autostart=check.get_active())
        self.set_status(t('autostart_on' if check.get_active() else 'autostart_off'))

    # interface mode (simple / full GIMP layout)
    def update_mode(self):
        layout = self.layout
        if layout is None:
            self.mode_label.set_text(t('mode_unavailable'))
            for widget in self.mode_widgets:
                widget.hide()
            return
        try:
            mode, pending = layout.current_mode(self.profile), layout.pending_mode(self.profile)
        except Exception as exc:
            self.mode_label.set_text(t('failed', exc))
            for widget in self.mode_widgets:
                widget.hide()
            return
        text = t('mode_simple' if mode == 'simple' else 'mode_full')
        if pending:
            text += '\n' + t('pending_' + pending)
        self.mode_label.set_text(text)
        self.mode_button.set_label(t('cancel_pending') if pending
                                   else t('switch_to_full' if mode == 'simple' else 'switch_to_simple'))
        for widget in self.mode_widgets:
            widget.show()

    def require_layout(self):
        if self.layout is None:
            raise UserMessage(t('mode_unavailable'))
        return self.layout

    def toggle_mode(self):
        layout = self.require_layout()
        if layout.pending_mode(self.profile):
            # The same button cancels; ask first so a second "did it work?" click cannot undo the switch.
            if not self.confirm(t('confirm_cancel')):
                return
            layout.cancel_pending(self.profile)
            self.update_mode()
            self.set_status(t('pending_cancelled'))
            return
        self.request_layout('full' if layout.current_mode(self.profile) == 'simple' else 'simple')

    def request_layout(self, mode, tools=None):
        """Schedule a layout change; GIMP only reads its layout files when it starts."""
        layout = self.require_layout()
        choice = self.ask_switch()
        if choice is None:
            return
        layout.schedule(mode, restart=choice == 'now', profile=self.profile, tools=tools)
        self.update_mode()
        self.set_status(t('pending_' + mode))
        if choice == 'now':
            self.quit_gimp()

    def ask_switch(self):
        """'now' (close and restart GIMP), 'later' (when GIMP is closed) or None (cancelled)."""
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.NONE, text=t('confirm_switch'))
        dialog.add_buttons(_('_Cancel'), Gtk.ResponseType.CANCEL, t('switch_later'), 1, t('switch_now'), 2)
        dialog.set_default_response(2)
        response = dialog.run()
        dialog.destroy()
        return {2: 'now', 1: 'later'}.get(response)

    def quit_gimp(self):
        """Ask GIMP to quit normally; GIMP itself asks about unsaved images (and may be cancelled)."""
        proc = Gimp.get_pdb().lookup_procedure('gimp-quit')
        config = proc.create_config()
        config.set_property('force', False)
        proc.run(config)
