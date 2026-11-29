"""Unit tests for profile.py. Pure Python, no GIMP needed: python -m unittest discover tests"""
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
    spec = importlib.util.spec_from_file_location('gimp_prosty_profile_under_test', PROJECT / 'profile.py')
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


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='gimp-prosty-test-'))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.gp = load_module()
        root = self.tmp / 'project'
        (root / 'gimp-prosty').mkdir(parents=True)
        shutil.copy2(PROJECT / 'gimp-prosty' / 'gimp-prosty.py', root / 'gimp-prosty' / 'gimp-prosty.py')
        for name, value in {'ROOT': root, 'STATE': root / 'profile-state.json',
                            'PENDING': root / 'pending-mode.json', 'LOCK': root / 'pending-mode.lock',
                            'LOG': root / 'profile.log'}.items():
            setattr(self.gp, name, value)
        self.root = root
        self.profile = self.tmp / 'GIMP' / '3.2'

    def seed(self, gimprc=GIMPRC, toolrc=TOOLRC, sessionrc=SESSIONRC):
        self.profile.mkdir(parents=True, exist_ok=True)
        for name, text in (('gimprc', gimprc), ('toolrc', toolrc), ('sessionrc', sessionrc)):
            if text is not None:
                (self.profile / name).write_text(text, encoding='utf-8')

    def text(self, name):
        return (self.profile / name).read_text(encoding='utf-8')

    # --- B1: fresh or incomplete profiles ---------------------------------------------------

    def test_install_on_never_started_gimp(self):
        self.gp.install(self.profile)
        rc = self.text('gimprc')
        self.assertIn('(toolbox-groups no)', rc)
        self.assertIn('(language "en")', rc)
        self.assertIn('gimp-move-tool', self.text('toolrc'))
        self.assertIn('GIMP Prosty workspace', self.text('sessionrc'))
        plugin = self.profile / 'plug-ins' / 'gimp-prosty'
        self.assertTrue((plugin / 'gimp-prosty.py').is_file())
        self.assertEqual(json.loads((self.profile / 'gimp-prosty-project.json').read_text())['project'], str(self.root))
        self.assertEqual(sorted(p.name for p in plugin.iterdir()), ['gimp-prosty.py'])
        self.assertTrue(self.gp.STATE.is_file())

    def test_install_without_toolrc(self):
        self.seed(toolrc=None, sessionrc=None)
        self.gp.install(self.profile)
        self.assertIn('(language "pl")', self.text('gimprc'))
        self.assertIn('(visible yes)', self.text('toolrc'))

    def test_restore_after_fresh_install_removes_created_files(self):
        self.gp.install(self.profile)
        self.gp.restore(self.profile)
        rc = self.text('gimprc')
        for key in self.gp.MANAGED_KEYS:
            self.assertNotIn('(' + key + ' ', rc)
        self.assertFalse((self.profile / 'toolrc').exists())
        self.assertFalse((self.profile / 'sessionrc').exists())
        self.assertFalse(self.gp.STATE.exists())

    # --- B2: restore must not report success when it cannot restore --------------------------

    def test_restore_without_state(self):
        self.seed()
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)
        self.assertEqual(self.text('gimprc'), GIMPRC)

    def test_restore_with_missing_backup_changes_nothing(self):
        self.seed()
        self.gp.install(self.profile)
        installed = self.text('toolrc')
        shutil.rmtree(self.root / 'backups')
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)
        self.assertEqual(self.text('toolrc'), installed)
        self.assertTrue(self.gp.STATE.exists())

    def test_corrupted_state(self):
        self.seed()
        self.gp.STATE.write_text('{oops', encoding='utf-8')
        with self.assertRaises(self.gp.UserError):
            self.gp.restore(self.profile)

    # --- B3 and selective gimprc restore -----------------------------------------------------

    def test_roundtrip_restores_layout_and_keeps_other_preferences(self):
        self.seed()
        self.gp.install(self.profile)
        # A preference changed while the simple workspace was active must survive restore.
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

    def test_restore_of_legacy_state(self):
        self.seed()
        backup = self.root / 'backups' / 'old'
        backup.mkdir(parents=True)
        for name in ('gimprc', 'toolrc', 'sessionrc'):
            shutil.copy2(self.profile / name, backup / name)
        self.gp.STATE.write_text(json.dumps({'backup': str(backup)}), encoding='utf-8')
        self.gp.install(self.profile)
        self.gp.restore(self.profile)
        self.assertIn('(toolbox-groups yes)', self.text('gimprc'))
        self.assertEqual(self.text('toolrc'), TOOLRC)

    # --- B4 and B8 ----------------------------------------------------------------------------

    def test_reinstall_after_restore_makes_fresh_backup(self):
        self.seed()
        first = self.gp.install(self.profile)
        self.gp.restore(self.profile)
        second = self.gp.install(self.profile)
        self.assertNotEqual(first, second)
        self.assertEqual(len(list((self.root / 'backups').iterdir())), 2)

    def test_repeated_install_is_stable(self):
        self.seed()
        self.gp.install(self.profile)
        once = self.text('gimprc')
        self.gp.install(self.profile)
        self.gp.install(self.profile)
        self.assertEqual(self.text('gimprc'), once)
        self.assertNotIn('\n\n\n', once)
        self.assertEqual(len(list((self.root / 'backups').iterdir())), 1)

    def test_toolrc_hides_other_tools_including_grouped_ones(self):
        self.seed()
        self.gp.install(self.profile)
        toolrc = self.text('toolrc')
        self.assertIn('(GimpToolInfo "gimp-align-tool" (visible no))', toolrc)
        self.assertIn('(GimpToolInfo "gimp-blur-tool" (visible no))', toolrc)
        self.assertIn('(GimpToolInfo "gimp-move-tool" (visible yes))', toolrc)
        self.assertEqual(toolrc.count('"gimp-move-tool"'), 1)

    # --- helpers --------------------------------------------------------------------------------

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

    # --- command line -------------------------------------------------------------------------

    def test_main_refuses_while_gimp_runs(self):
        self.seed()
        with mock.patch.object(self.gp, 'gimp_running', return_value=True), \
                mock.patch.object(self.gp, 'profile_dir', return_value=self.profile), \
                mock.patch('builtins.print'):
            self.assertEqual(self.gp.main(['install']), 1)
        self.assertEqual(self.text('gimprc'), GIMPRC)

    def test_main_install_and_restore(self):
        self.seed()
        with mock.patch.object(self.gp, 'gimp_running', return_value=False), \
                mock.patch.object(self.gp, 'profile_dir', return_value=self.profile), \
                mock.patch('builtins.print'):
            self.assertEqual(self.gp.main(['install']), 0)
            self.assertEqual(self.gp.main(['restore']), 0)
            self.assertEqual(self.gp.main(['restore']), 1)  # nothing left to restore
        self.assertEqual(self.text('toolrc'), TOOLRC)

    # --- F8: switch requested from the panel ----------------------------------------------------

    def apply(self, **kwargs):
        with mock.patch.object(self.gp, 'profile_dir', return_value=self.profile):
            return self.gp.apply_pending(settle=0, running=lambda: False, **kwargs)

    def test_pending_switch_to_full_and_back(self):
        self.seed()
        self.gp.install(self.profile)
        self.gp.PENDING.write_text(json.dumps({'mode': 'full'}), encoding='utf-8')
        self.assertIn('pełny', self.apply())
        self.assertEqual(self.gp.current_mode(), 'full')
        self.assertFalse(self.gp.PENDING.exists())
        self.assertEqual(self.text('toolrc'), TOOLRC)
        self.gp.PENDING.write_text(json.dumps({'mode': 'simple'}), encoding='utf-8')
        self.assertIn('prosty', self.apply())
        self.assertEqual(self.gp.current_mode(), 'simple')

    def test_cancelled_or_locked_switch_does_nothing(self):
        self.seed()
        self.assertIsNone(self.apply())
        self.gp.PENDING.write_text(json.dumps({'mode': 'simple'}), encoding='utf-8')
        self.gp.LOCK.write_text('', encoding='utf-8')
        self.assertIsNone(self.apply())
        self.assertEqual(self.gp.current_mode(), 'full')

    def test_schedule_records_helper_and_restarts_it(self):
        fake = mock.Mock(pid=4321)
        with mock.patch.object(self.gp.subprocess, 'Popen', return_value=fake) as popen:
            self.gp.schedule('full')
            self.assertEqual(self.gp.read_pending()['helper'], 4321)
            self.assertIn('apply-pending', popen.call_args[0][0])
            with mock.patch.object(self.gp, 'process_alive', return_value=True):
                self.assertFalse(self.gp.ensure_helper())
            with mock.patch.object(self.gp, 'process_alive', return_value=False):
                self.assertTrue(self.gp.ensure_helper())
            self.assertEqual(popen.call_count, 2)
        self.gp.cancel_pending()
        self.assertIsNone(self.gp.pending_mode())
        with self.assertRaises(ValueError):
            self.gp.schedule('other')

    def test_switch_now_restarts_gimp_after_applying(self):
        self.seed()
        self.gp.install(self.profile)
        with mock.patch.object(self.gp.subprocess, 'Popen', return_value=mock.Mock(pid=1)):
            self.gp.schedule('full', restart=True)
        self.assertTrue(self.gp.read_pending()['restart'])
        launcher = mock.Mock(return_value=True)
        self.assertIsNone(self.apply(launch=launcher), 'GIMP itself shows the result, no message box')
        launcher.assert_called_once()
        self.assertEqual(self.gp.current_mode(), 'full')

    def test_late_close_does_not_restart_gimp(self):
        self.seed()
        self.gp.install(self.profile)
        # "Close and restart" was chosen, but GIMP stayed open (unsaved images) and was closed much later.
        self.gp.PENDING.write_text(json.dumps({'mode': 'full', 'restart': True,
                                               'requested': '2000-01-01T00:00:00'}), encoding='utf-8')
        launcher = mock.Mock(return_value=True)
        self.assertIn('pełny', self.apply(launch=launcher))
        launcher.assert_not_called()

    def test_invalid_pending_file_is_ignored(self):
        self.gp.PENDING.write_text('{"mode": "weird"}', encoding='utf-8')
        self.assertIsNone(self.gp.pending_mode())

    def test_switch_waits_while_gimp_runs(self):
        self.seed()
        self.gp.PENDING.write_text(json.dumps({'mode': 'simple'}), encoding='utf-8')
        calls = iter([True, True, False, False])
        with mock.patch.object(self.gp, 'profile_dir', return_value=self.profile):
            message = self.gp.apply_pending(poll=0, settle=0, running=lambda: next(calls))
        self.assertIn('prosty', message)


if __name__ == '__main__':
    unittest.main()
