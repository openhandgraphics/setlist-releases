import copy
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import app
import core
import music_to_find as find


class DeleteChecklistTests(unittest.TestCase):
    def test_real_actions_delete_only_selected_restore_after_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, 'DATA', Path(folder)):
            instance = app.App()
            untouched = {}
            for name in ('song.mp3', 'Exported.vdjfolder', 'session.json'):
                path = Path(folder) / name
                path.write_bytes(b'keep these exact bytes')
                untouched[path] = path.read_bytes()
            a = instance.action('createMusicToFind', dict(name='First', text='Song - Artist'))
            b = instance.action('createMusicToFind', dict(name='Second', text='Other - Artist'))
            instance.action('deleteMusicToFind', {'id': b['id']})
            data = instance.action('musicToFind', {})
            self.assertEqual(data['lists'], [a])
            self.assertEqual(data['deletedList'], b)
            # The normal app action after reopening, not a special test deletion path.
            reopened = app.App()
            self.assertEqual(reopened.action('restoreMusicToFind', {'id': b['id']}), b)
            self.assertEqual(reopened.action('musicToFind', {})['lists'], [a, b])
            for path, expected in untouched.items():
                self.assertEqual(path.read_bytes(), expected)

    def test_empty_invalid_id_and_last_delete_undo(self):
        with tempfile.TemporaryDirectory() as folder:
            service = find.Service(folder)
            for key in (None, '', 'missing', ['bad']):
                with self.assertRaises(ValueError): service.delete(key)
            a = service.store.create('Only list', 'Song - Artist', 'title-artist')
            service.delete(a['id'])
            self.assertEqual(service.info()['lists'], [])
            before = service.store.path.read_bytes()
            with self.assertRaises(ValueError): service.restore('wrong')
            self.assertEqual(service.store.path.read_bytes(), before)
            service.restore(a['id'])
            self.assertNotIn('deletedList', service.info())

    def test_failed_delete_and_restore_are_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            service = find.Service(folder)
            item = service.store.create('List', 'Song - Artist', 'title-artist')
            for operation in (service.delete, service.restore):
                before = service.store.path.read_bytes()
                with patch.object(Path, 'replace', side_effect=OSError('disk full')):
                    with self.assertRaises(OSError): operation(item['id'])
                self.assertEqual(service.store.path.read_bytes(), before)
                self.assertEqual(list(Path(folder).glob('*.tmp')), [])
                if operation == service.delete: service.delete(item['id'])

    def test_active_recheck_and_stop_must_finish_before_deleting(self):
        with tempfile.TemporaryDirectory() as folder:
            service = find.Service(folder)
            item = service.store.create('List', 'Song - Artist', 'title-artist')
            entered, release = threading.Event(), threading.Event()
            def scan(root, checkpoint, **kwargs):
                entered.set()
                release.wait(5)
                checkpoint('finish')
                return [], [], []
            with patch.object(core, 'scan', side_effect=scan):
                service.start(item['id'], folder)
                self.assertTrue(entered.wait(2))
                try:
                    with self.assertRaisesRegex(ValueError, 'Stop'): service.delete(item['id'])
                    service.stop()
                    with self.assertRaisesRegex(ValueError, 'Stop'): service.delete(item['id'])
                finally: release.set()
                deadline = time.monotonic() + 3
                while service.info()['job']['state'] == 'running' and time.monotonic() < deadline:
                    time.sleep(.01)
                self.assertEqual(service.info()['job']['state'], 'stopped')
            service.delete(item['id'])
            self.assertEqual(service.info()['lists'], [])
            with self.assertRaises(ValueError): service.start(item['id'], folder)

    def test_corrupt_recovery_data_and_full_restore_leave_file_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            store = find.Store(folder)
            item = store.create('List', 'Song - Artist', 'title-artist')
            store.delete(item['id'])
            data = store.read()
            for i in range(100):
                row = copy.deepcopy(item); row['id'] = str(i)
                data['lists'].append(row)
            store.write(data)
            before = store.path.read_bytes()
            with self.assertRaises(ValueError): store.restore(item['id'])
            self.assertEqual(store.path.read_bytes(), before)
            data['deletedList']['entries'] = []
            with self.assertRaises(ValueError): store.write(data)
            self.assertEqual(store.path.read_bytes(), before)
