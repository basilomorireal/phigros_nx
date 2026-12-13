from pathlib import Path
import tempfile
import unittest
import zipfile

from stage_global_4_1_0_1 import stage, stage_assets
from verify_global_4_1_0_1 import HASHES


class AssetStaging(unittest.TestCase):
    def run_stage(self, archives):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        paths = []
        for index, entries in enumerate(archives):
            path = root / f'{index}.apk'
            with zipfile.ZipFile(path, 'w') as archive:
                for name, content in entries:
                    archive.writestr(name, content)
            paths.append(path)
        output = root / 'output'
        stage_assets(paths, output)
        return output

    def test_joins_split_files_in_numeric_order(self):
        parts = [(f'assets/bin/Data/a.split{i}', bytes([i])) for i in range(12)]
        output = self.run_stage([parts[:6], parts[6:]])
        self.assertEqual((output / 'assets/bin/Data/a').read_bytes(), bytes(range(12)))
        self.assertEqual(len(list((output / 'assets/bin/Data').iterdir())), 1)

    def test_rejects_missing_parts(self):
        with self.assertRaises(ValueError):
            self.run_stage([[('assets/a.split0', b'a'), ('assets/a.split2', b'c')]])

    def test_rejects_conflicting_assets(self):
        for entries in [
            [[('assets/a', b'a')], [('assets/a', b'b')]],
            [[('assets/a', b'a'), ('assets/a.split0', b'b')]],
        ]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.run_stage(entries)

    def test_rejects_unsafe_paths(self):
        for name in ['assets/../../outside', 'assets/C:/outside', 'assets/..\\outside']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.run_stage([[(name, b'bad')]])

    def test_existing_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'existing'
            output.mkdir()
            (output / 'keep').write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                stage_assets([], output)
            self.assertEqual((output / 'keep').read_bytes(), b'original')

    def test_unsupported_libraries_fail_before_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with zipfile.ZipFile(root / 'config.arm64_v8a.apk', 'w') as archive:
                for name in HASHES:
                    archive.writestr('lib/arm64-v8a/' + name, b'wrong library')
            with self.assertRaises(ValueError):
                stage(root, root / 'output')
            self.assertFalse((root / 'output').exists())


if __name__ == '__main__':
    unittest.main()
