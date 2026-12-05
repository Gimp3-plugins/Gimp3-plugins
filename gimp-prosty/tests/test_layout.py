"""Unit tests for the layout installer (gp_layout.py). No GIMP needed: python -m unittest discover tests"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

PROJECT = Path(__file__).resolve().parent.parent


def load_module():
    spec = importlib.util.spec_from_file_location('gimp_prosty_profile_under_test', PROJECT / 'gimp-prosty' / 'gp_layout.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GIMPRC = '''# GIMP gimprc
(prev-language "pl")
(theme "Dark")
(toolbox-groups yes)
(font-relative-size 1.0)

# end of gimprc
'''
TOOLRC = '''# GIMP toolrc
(file-version 1)
(GimpToolGroup "tool group"
    (children
        (GimpToolInfo "gimp-move-tool" (visible yes))
        (GimpToolInfo "gimp-align-tool" (visible yes))))
(GimpToolInfo "gimp-blur-tool" (visible yes))
'''
SESSIONRC = '(session-info "toplevel" (factory-entry "gimp-single-image-window"))\n'


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='gimp-prosty-test-'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.gp = load_module()
        self.root = self.tmp / 'project'
        shutil.copytree(PROJECT / 'gimp-prosty', self.root / 'gimp-prosty', ignore=shutil.ignore_patterns('__pycache__'))
        self.gp.SOURCE = self.root / 'gimp-prosty'
        self.profile = self.tmp / 'GIMP' / '3.2'
        self.data = self.profile / 'gimp-prosty-data'

    def seed(self, gimprc=GIMPRC, toolrc=TOOLRC, sessionrc=SESSIONRC, profile=None):
        profile = profile or self.profile
        profile.mkdir(parents=True, exist_ok=True)
        for name, text in (('gimprc', gimprc), ('toolrc', toolrc), ('sessionrc', sessionrc)):
            if text is not None:
                (profile / name).write_text(text, encoding='utf-8')

    def text(self, name, profile=None):
        return ((profile or self.profile) / name).read_text(encoding='utf-8')

    # --- fresh or incomplete profiles ---------------------------------------------------------

    def test_install_on_never_started_gimp_hides_every_other_tool(self):
        self.gp.install(self.profile)
        self.assertIn('(toolbox-groups no)', self.text('gimprc'))
        self.assertIn('(language "en")', self.text('gimprc'))
        toolrc = self.text('toolrc')
        self.assertIn('(GimpToolInfo "gimp-warp-tool" (visible no))', toolrc)
        self.assertEqual(self.gp.visible_tools(toolrc), list(self.gp.DEFAULT_TOOLS))
        self.assertIn('GIMP Prosty workspace', self.text('sessionrc'))
        plugin = self.profile / 'plug-ins' / 'gimp-prosty'
        self.assertTrue((plugin / 'gimp-prosty.py').is_file())
        self.assertTrue((plugin / 'gp_layout.py').is_file())
        self.assertEqual(self.gp.current_mode(self.profile), 'simple')

    def test_basic_tools_are_visible(self):
        for tool in ('move', 'rect-select', 'ellipse-select', 'free-select', 'fuzzy-select', 'crop',
                     'unified-transform', 'bucket-fill', 'gradient', 'paintbrush', 'pencil', 'eraser',
                     'clone', 'heal', 'text', 'color-picker', 'zoom'):
            self.assertIn(tool, self.gp.DEFAULT_TOOLS)
            self.assertIn(tool, self.gp.ALL_TOOLS)

    def test_restore_after_fresh_install_removes_created_files(self):
        self.gp.install(self.profile)
        self.gp.restore(self.profile)
        for key in self.gp.MANAGED_KEYS:
            self.assertNotIn('(' + key + ' ', self.text('gimprc'))
        self.assertFalse((self.profile / 'toolrc').exists())
        self.assertFalse((self.profile / 'sessionrc').exists())
        self.assertEqual(self.gp.current_mode(self.profile), 'full')

    # --- B1: state lives in the GIMP profile ---------------------------------------------------

    def test_state_survives_moving_the_project_folder(self):
        self.seed()
        self.gp.install(self.profile)
        moved = self.tmp / 'moved'
        shutil.move(self.root, moved)
        self.gp.SOURCE = moved / 'gimp-prosty'
        self.assertEqual(self.gp.current_mode(self.profile), 'simple')
        self.gp.install(self.profile)
        self.gp.restore(self.profile)
        self.assertEqual(self.text('sessionrc'), SESSIONRC)
        self.assertEqual(self.text('toolrc'), TOOLRC)

    def test_already_simple_layout_without_state_is_not_taken_for_the_original(self):
        self.seed()
        self.gp.install(self.profile)
        shutil.rmtree(self.data)  # the state was lost, GIMP still shows the simple layout
        self.assertEqual(self.gp.current_mode(self.profile), 'simple')
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)
        (self.profile / 'sessionrc').write_text('# window on the second monitor\n', encoding='utf-8')
        self.gp.install(self.profile)
        self.assertEqual(self.text('sessionrc'), '# window on the second monitor\n')
        self.assertTrue(self.gp.load_state(self.profile)['original_unknown'])
        self.gp.restore(self.profile)
        self.assertNotIn('toolbox-groups', self.text('gimprc'))
        self.assertIn('(language ', self.text('gimprc'))
        self.assertFalse((self.profile / 'toolrc').exists())
        self.assertEqual(self.gp.current_mode(self.profile), 'full')

    def test_repair_returns_gimp_defaults_and_keeps_a_copy(self):
        self.seed()
        self.gp.install(self.profile)
        simple = self.text('toolrc')
        backup = Path(self.gp.reset_defaults(self.profile))
        self.assertEqual((backup / 'toolrc').read_text(encoding='utf-8'), simple)
        self.assertFalse((self.profile / 'sessionrc').exists())
        self.assertIn('(theme "Dark")', self.text('gimprc'))
        self.assertEqual(self.gp.current_mode(self.profile), 'full')

    def test_legacy_state_in_project_folder_is_migrated(self):
        self.seed()
        backup = self.root / 'backups' / 'old'
        backup.mkdir(parents=True)
        for name in ('gimprc', 'toolrc', 'sessionrc'):
            shutil.copy2(self.profile / name, backup / name)
        (self.root / 'profile-state.json').write_text(json.dumps({'backup': str(backup)}), encoding='utf-8')
        self.seed(toolrc='# simple\n', sessionrc='# simple\n')
        self.gp.install(self.profile)
        shutil.rmtree(backup)
        self.gp.restore(self.profile)
        self.assertEqual(self.text('toolrc'), TOOLRC)
        self.assertFalse((self.root / 'profile-state.json').exists())

    # --- B2: one state per profile --------------------------------------------------------------

    def test_each_gimp_version_gets_its_own_backup(self):
        other = self.tmp / 'GIMP' / '3.4'
        self.seed(sessionrc='A\n')
        self.seed(sessionrc='B\n', profile=other)
        self.gp.install(self.profile)
        self.gp.install(other)
        self.gp.restore(other)
        self.assertEqual(self.text('sessionrc', other), 'B\n')
        self.assertEqual(self.gp.current_mode(self.profile), 'simple')
        self.gp.restore(self.profile)
        self.assertEqual(self.text('sessionrc'), 'A\n')

    # --- restore must not report success when it cannot restore ---------------------------------

    def test_restore_without_state(self):
        self.seed()
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)
        self.assertEqual(self.text('gimprc'), GIMPRC)

    def test_restore_with_missing_backup_changes_nothing(self):
        self.seed()
        self.gp.install(self.profile)
        installed = self.text('toolrc')
        shutil.rmtree(self.data / 'backups')
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)
        self.assertEqual(self.text('toolrc'), installed)
        self.assertEqual(self.gp.current_mode(self.profile), 'simple')

    def test_corrupted_state(self):
        self.seed()
        self.data.mkdir(parents=True)
        (self.data / 'state.json').write_text('{oops', encoding='utf-8')
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)

    def test_roundtrip_restores_layout_and_keeps_other_preferences(self):
        self.seed()
        self.gp.install(self.profile)
        (self.profile / 'gimprc').write_text(self.text('gimprc').replace('(theme "Dark")', '(theme "Light")'),
                                             encoding='utf-8')
        self.gp.restore(self.profile)
        rc = self.text('gimprc')
        self.assertIn('(theme "Light")', rc)
        self.assertIn('(toolbox-groups yes)', rc)
        self.assertIn('(font-relative-size 1.0)', rc)
        self.assertNotIn('(language ', rc)
        self.assertNotIn('custom-icon-size', rc)
        self.assertEqual(self.text('toolrc'), TOOLRC)
        self.assertEqual(self.text('sessionrc'), SESSIONRC)

    def test_reinstall_after_restore_makes_fresh_backup(self):
        self.seed()
        first = self.gp.install(self.profile)
        self.gp.restore(self.profile)
        self.assertNotEqual(first, self.gp.install(self.profile))

    def test_repeated_install_is_stable(self):
        self.seed()
        self.gp.install(self.profile)
        once = self.text('gimprc')
        self.gp.install(self.profile)
        self.assertEqual(self.text('gimprc'), once)
        self.assertEqual(len(list((self.data / 'backups').iterdir())), 1)

    # --- B5: the user's own layout changes survive ----------------------------------------------

    def test_user_changes_in_simple_mode_survive_reinstall_and_switching(self):
        self.seed()
        self.gp.install(self.profile)
        mine = self.gp.build_toolrc(self.text('toolrc'), ['move', 'warp'])
        (self.profile / 'toolrc').write_text(mine, encoding='utf-8')
        (self.profile / 'sessionrc').write_text('# my docks\n', encoding='utf-8')
        self.gp.install(self.profile)
        self.assertEqual(self.gp.visible_tools(self.text('toolrc')), ['move', 'warp'])
        self.assertEqual(self.text('sessionrc'), '# my docks\n')
        self.gp.restore(self.profile)
        self.gp.install(self.profile)
        self.assertEqual(self.gp.visible_tools(self.text('toolrc')), ['move', 'warp'])
        self.assertEqual(self.text('sessionrc'), '# my docks\n')

    # --- tool chooser ----------------------------------------------------------------------------

    def test_chosen_tools_are_installed_and_unknown_names_ignored(self):
        self.seed()
        self.gp.install(self.profile, tools=['crop', 'text', 'no-such-tool'])
        self.assertEqual(self.gp.visible_tools(self.text('toolrc')), ['crop', 'text'])
        self.assertEqual(self.gp.selected_tools(self.profile), ['crop', 'text'])
        with self.assertRaises(self.gp.UserError):
            self.gp.install(self.profile, tools=[])

    def test_toolrc_hides_other_tools_including_grouped_ones(self):
        self.seed()
        self.gp.install(self.profile)
        toolrc = self.text('toolrc')
        self.assertIn('(GimpToolInfo "gimp-align-tool" (visible no))', toolrc)
        self.assertIn('(GimpToolInfo "gimp-blur-tool" (visible no))', toolrc)
        self.assertEqual(toolrc.count('"gimp-move-tool"'), 1)

    def test_visible_tools_reads_the_format_written_by_gimp(self):
        text = ('(GimpToolInfo "gimp-move-tool"\n    (icon-name "gimp-tool-move")\n    (visible yes))\n'
                '(GimpToolInfo "gimp-warp-tool"\n    (icon-name "x")\n    (visible no))\n')
        self.assertEqual(self.gp.visible_tools(text), ['move'])

    # --- helpers ---------------------------------------------------------------------------------

    def test_rc_set_does_not_touch_prev_language(self):
        rc = self.gp.rc_set('(prev-language "pl")\n(language "de")\n', 'language', None)
        self.assertEqual(rc, '(prev-language "pl")\n')

    def test_detect_language(self):
        self.assertEqual(self.gp.detect_language('(prev-language "LANGID-1045")'), 'pl_PL')
        self.assertEqual(self.gp.detect_language('(prev-language "LANGID-0x415")'), 'pl_PL')
        self.assertEqual(self.gp.detect_language('(prev-language "LANGID-zz")'), 'en')
        self.assertEqual(self.gp.detect_language(''), 'en')

    def test_process_pattern(self):
        for name in ('gimp-3.exe', 'gimp-3.2.exe', 'gimp.exe', 'GIMP-3.EXE', 'gimp-console-3.2.exe'):
            self.assertTrue(self.gp.GIMP_PROCESS.match(name), name)
        for name in ('gimptool-3.exe', 'gimp-debug-tool.exe', 'python.exe'):
            self.assertFalse(self.gp.GIMP_PROCESS.match(name), name)

    def test_unknown_process_list_counts_as_running(self):
        with mock.patch.object(self.gp.subprocess, 'run', side_effect=OSError('no tasklist')):
            self.assertTrue(self.gp.gimp_running())

    def test_gimp_detection(self):
        bin_dir = self.tmp / 'Programs' / 'GIMP 3' / 'bin'
        bin_dir.mkdir(parents=True)
        for name in ('gimp-3.exe', 'gimp-3.2.exe', 'gimp-console-3.2.exe'):
            (bin_dir / name).write_bytes(b'')
        env = {'GIMP_PROSTY_BIN': str(bin_dir), 'APPDATA': str(self.tmp / 'Roaming')}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(self.gp.find_gimp_bin(), bin_dir)
            self.assertEqual(self.gp.gimp_version(bin_dir), '3.2')
            self.assertEqual(self.gp.profile_dir(), self.tmp / 'Roaming' / 'GIMP' / '3.2')
        with mock.patch.dict(os.environ, {'GIMP3_DIRECTORY': str(self.profile)}, clear=True):
            self.assertEqual(self.gp.profile_dir(), self.profile)

    # --- command line ----------------------------------------------------------------------------

    def cli(self, *args, running=False):
        with mock.patch.object(self.gp, 'gimp_running', return_value=running), mock.patch('builtins.print'):
            return self.gp.main([*args, '--profile', str(self.profile)])

    def test_main_refuses_while_gimp_runs(self):
        self.seed()
        self.assertEqual(self.cli('install', running=True), 1)
        self.assertEqual(self.text('gimprc'), GIMPRC)

    def test_main_install_restore_repair(self):
        self.seed()
        self.assertEqual(self.cli('install'), 0)
        self.assertEqual(self.cli('restore'), 0)
        self.assertEqual(self.cli('restore'), 1)
        self.assertEqual(self.text('toolrc'), TOOLRC)
        self.assertEqual(self.cli('install'), 0)
        self.assertEqual(self.cli('repair'), 0)
        self.assertFalse((self.profile / 'toolrc').exists())

    # --- switch requested from the panel ----------------------------------------------------------

    def apply(self, **kwargs):
        return self.gp.apply_pending(self.profile, settle=0, running=lambda: False, **kwargs)

    def request(self, **data):
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / 'pending-mode.json').write_text(json.dumps(data), encoding='utf-8')

    def test_pending_switch_to_full_and_back(self):
        self.seed()
        self.gp.install(self.profile)
        self.request(mode='full')
        self.assertIn('pełny', self.apply())
        self.assertIsNone(self.gp.pending_mode(self.profile))
        self.assertEqual(self.text('toolrc'), TOOLRC)
        self.request(mode='simple', tools=['crop'])
        self.assertIn('prosty', self.apply())
        self.assertEqual(self.gp.visible_tools(self.text('toolrc')), ['crop'])

    def test_pending_default_and_full_without_backup(self):
        self.seed()
        self.gp.install(self.profile)
        self.request(mode='default')
        self.apply()
        self.assertFalse((self.profile / 'toolrc').exists())
        self.gp.install(self.profile)
        (self.data / 'state.json').unlink()
        self.request(mode='full')
        self.apply()
        self.assertEqual(self.gp.current_mode(self.profile), 'full')

    def test_cancelled_or_locked_switch_does_nothing(self):
        self.seed()
        self.assertIsNone(self.apply())
        self.request(mode='simple')
        (self.data / 'pending-mode.lock').write_text('', encoding='utf-8')
        self.assertIsNone(self.apply())
        self.assertEqual(self.gp.current_mode(self.profile), 'full')

    def test_schedule_records_helper_and_restarts_it(self):
        fake = mock.Mock(pid=4321)
        with mock.patch.object(self.gp.subprocess, 'Popen', return_value=fake) as popen:
            self.gp.schedule('simple', profile=self.profile, tools=['crop'])
            self.assertEqual(self.gp.read_pending(self.profile)['helper'], 4321)
            command = popen.call_args[0][0]
            self.assertIn('apply-pending', command)
            self.assertIn(str(self.profile), command)
            with mock.patch.object(self.gp, 'process_alive', return_value=True):
                self.assertFalse(self.gp.ensure_helper(self.profile))
            with mock.patch.object(self.gp, 'process_alive', return_value=False):
                self.assertTrue(self.gp.ensure_helper(self.profile))
            self.assertEqual(self.gp.read_pending(self.profile)['tools'], ['crop'])
        self.gp.cancel_pending(self.profile)
        self.assertIsNone(self.gp.pending_mode(self.profile))
        with self.assertRaises(ValueError):
            self.gp.schedule('other', profile=self.profile)

    def test_switch_now_restarts_gimp_after_applying(self):
        self.seed()
        self.gp.install(self.profile)
        with mock.patch.object(self.gp.subprocess, 'Popen', return_value=mock.Mock(pid=1)):
            self.gp.schedule('full', restart=True, profile=self.profile)
        launcher = mock.Mock(return_value=True)
        self.assertIsNone(self.apply(launch=launcher))
        launcher.assert_called_once()

    def test_late_close_does_not_restart_gimp(self):
        self.seed()
        self.gp.install(self.profile)
        self.request(mode='full', restart=True, requested='2000-01-01T00:00:00')
        launcher = mock.Mock(return_value=True)
        self.assertIn('pełny', self.apply(launch=launcher))
        launcher.assert_not_called()

    def test_invalid_pending_file_is_ignored(self):
        self.request(mode='weird')
        self.assertIsNone(self.gp.pending_mode(self.profile))

    def test_switch_waits_while_gimp_runs(self):
        self.seed()
        self.request(mode='simple')
        calls = iter([True, True, False, False])
        self.assertIn('prosty', self.gp.apply_pending(self.profile, poll=0, settle=0, running=lambda: next(calls)))


if __name__ == '__main__':
    unittest.main()
