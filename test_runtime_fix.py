import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from update_runtime import CODE_FILES, VERSIONS, digest, install, wheel_path


class RuntimeUpdate(unittest.TestCase):
    def fixture(self, folder):
        root = folder / 'AI-Cover-Lab'
        site = root / 'runtime/python/Lib/site-packages'
        site.mkdir(parents=True)
        (root / 'runtime/python/python.exe').write_bytes(b'python')
        (root / 'app.py').write_text('# app')
        (root / 'lab_env.py').write_text('# old code')
        (site / 'torch').mkdir()
        (site / 'torch/version.py').write_text('old version')
        (site / 'torch-2.4.0+cu124.dist-info').mkdir()
        private = root / 'training/private/recording.wav'
        private.parent.mkdir(parents=True)
        private.write_bytes(b'private audio remains untouched')
        update = folder / 'update'
        (update / 'code').mkdir(parents=True)
        manifest = {'version': '0.1.1-beta', 'versions': VERSIONS, 'wheels': [], 'code': []}
        for name in sorted(CODE_FILES):
            file = update / 'code' / name
            file.write_text('# new code')
            manifest['code'].append({'name': name, 'bytes': file.stat().st_size, 'sha256': digest(file)})
        for package, version in VERSIONS.items():
            wheel = folder / (package + '.whl')
            with zipfile.ZipFile(wheel, 'w') as archive:
                archive.writestr(package + '/version.py', 'new version')
                archive.writestr(f'{package}-{version}.dist-info/METADATA', f'Name: {package}\nVersion: {version}')
            record = {'name': wheel.name, 'bytes': wheel.stat().st_size, 'sha256': digest(wheel)}
            manifest['wheels'].append({'package': package, 'bytes': record['bytes'],
                                       'sha256': record['sha256'], 'parts': [record]})
        (update / 'runtime-fix.json').write_text(json.dumps(manifest))
        return root, update, site, private

    def test_success_preserves_private_data_and_removes_old_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root, update, site, private = self.fixture(Path(folder))
            before = private.read_bytes()
            install(root, update, check=lambda root: None)
            self.assertEqual((site / 'torch/version.py').read_text(), 'new version')
            self.assertFalse((site / 'torch-2.4.0+cu124.dist-info').exists())
            self.assertEqual(private.read_bytes(), before)
            self.assertFalse(list((root / 'temp').glob('runtime-update-*')))

    def test_failed_native_check_rolls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            root, update, site, private = self.fixture(Path(folder))
            with self.assertRaisesRegex(RuntimeError, 'native failure'):
                install(root, update, check=mock.Mock(side_effect=RuntimeError('native failure')))
            self.assertEqual((site / 'torch/version.py').read_text(), 'old version')
            self.assertEqual((root / 'lab_env.py').read_text(), '# old code')
            self.assertTrue((site / 'torch-2.4.0+cu124.dist-info').exists())
            self.assertFalse((root / 'RUNTIME-FIX.json').exists())
            self.assertTrue(private.is_file())

    def test_corrupt_download_fails_before_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root, update, site, private = self.fixture(Path(folder))
            (Path(folder) / 'torch.whl').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                install(root, update, check=lambda root: None)
            self.assertEqual((site / 'torch/version.py').read_text(), 'old version')
            self.assertFalse((root / 'temp').exists())

    def test_unsafe_wheel_paths(self):
        for name in ('../outside.py', 'torch/../../outside.py', '/torch/a.py',
                     'torch\\a.py', 'torch/C:/a.py', 'unrelated/other.py'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                wheel_path(name, 'torch', VERSIONS['torch'])

    def test_one_package_cannot_replace_another(self):
        with self.assertRaises(ValueError):
            wheel_path('torch/version.py', 'torchaudio', VERSIONS['torchaudio'])

    @unittest.skipUnless(os.name == 'nt', 'Windows native bootstrap')
    def test_missing_bundled_dll_fails_even_with_host_runtime(self):
        from native_runtime import prepare
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            python = root / 'runtime/python/python.exe'
            python.parent.mkdir(parents=True)
            python.write_bytes(b'python')
            with mock.patch('native_runtime.os.add_dll_directory'), mock.patch('native_runtime.ctypes.WinDLL') as load:
                with self.assertRaisesRegex(RuntimeError, 'Bundled native runtime missing'):
                    prepare(root)
                load.assert_not_called()

    def test_incomplete_package_set_fails_before_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root, update, site, private = self.fixture(Path(folder))
            file = update / 'runtime-fix.json'
            manifest = json.loads(file.read_text())
            manifest['wheels'].pop()
            file.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'all three'):
                install(root, update, check=lambda root: None)
            self.assertTrue(private.is_file())
