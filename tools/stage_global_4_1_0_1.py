"""Stage extracted global 4.1.0.1 APKs into a NEW Switch game directory."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path, PurePosixPath
import re
import shutil
import zipfile

from verify_global_4_1_0_1 import HASHES, METADATA_PATH, METADATA_SHA256, verify_file


def stage_assets(apks, output):
    with ExitStack() as stack:
        entries = {}
        for apk in apks:
            archive = stack.enter_context(zipfile.ZipFile(apk))
            for info in archive.infolist():
                name = info.filename
                path = PurePosixPath(name)
                if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
                    raise ValueError(f'Unsafe archive path: {name}')
                if info.is_dir() or not name.startswith('assets/'):
                    continue
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(f'Archive symlink: {name}')
                key = str(path)
                if key in entries:
                    raise ValueError(f'Duplicate asset: {key}')
                entries[key] = (archive, info)
        groups = {}
        files = {}
        for name, entry in entries.items():
            match = re.fullmatch(r'(.+)\.split(\d+)', name)
            if match:
                base, index = match[1], int(match[2])
                parts = groups.setdefault(base, {})
                if index in parts:
                    raise ValueError(f'Duplicate split index: {name}')
                parts[index] = entry
            else:
                files[name] = [entry]
        for base, parts in groups.items():
            if base in files or sorted(parts) != list(range(len(parts))):
                raise ValueError(f'Conflicting or missing split parts: {base}')
            files[base] = [parts[index] for index in range(len(parts))]
        # Validate the entire layout before creating anything; never replace an existing destination.
        output.mkdir()
        for name, parts in files.items():
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as target:
                for archive, info in parts:
                    with archive.open(info) as source:
                        shutil.copyfileobj(source, target, 1024 * 1024)
        return len(files), len(groups)


def stage(apk_directory, output):
    apks = [apk_directory / name for name in (
        'com.PigeonGames.Phigros.apk', 'UnityDataAssetPack.apk', 'UnityStreamingAssetsPack.apk')]
    # Check libraries before copying several gigabytes of assets.
    with zipfile.ZipFile(apk_directory / 'config.arm64_v8a.apk') as archive:
        libraries = {name: archive.read('lib/arm64-v8a/' + name) for name in HASHES}
    for name, content in libraries.items():
        if hashlib.sha256(content).hexdigest() != HASHES[name]:
            raise ValueError(f'Unsupported {name}; expected global 4.1.0.1')
    count, groups = stage_assets(apks, output)
    for name, content in libraries.items():
        with (output / name).open('xb') as target:
            target.write(content)
    verify_file(output / METADATA_PATH, METADATA_SHA256)
    print(f'Staged {count} asset files; joined {groups} split groups. Originals unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk_directory', type=Path)
    parser.add_argument('output', type=Path, help='New directory; must not already exist')
    args = parser.parse_args()
    try:
        stage(args.apk_directory, args.output)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f'FAIL: {error}\n')
