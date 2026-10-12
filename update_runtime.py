"""Install the verified offline runtime update without touching models or audio."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

VERSIONS = {'torch': '2.4.1+cu124', 'torchaudio': '2.4.1+cu124',
            'torchvision': '0.19.1+cu124'}
CODE_FILES = {'lab_env.py', 'native_runtime.py', 'check_runtime.py', 'start.ps1', 'update_runtime.py',
              'verify_offline.py', 'test_runtime_fix.py'}
TOP_LEVEL = {'torch', 'torchgen', 'functorch', 'caffe2', 'torchaudio',
             'torio', 'torchvision', 'torchvision.libs'}
PACKAGE_ROOTS = {'torch': {'torch', 'torchgen', 'functorch', 'caffe2'},
                 'torchaudio': {'torchaudio', 'torio'},
                 'torchvision': {'torchvision', 'torchvision.libs'}}


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def verified_file(folder, record):
    name = record['name']
    if not isinstance(name, str) or Path(name).name != name or '/' in name or '\\' in name:
        raise ValueError('Unsafe update filename')
    file = folder / name
    if not file.is_file() or file.is_symlink():
        raise ValueError('Missing update file: ' + name)
    if file.stat().st_size != record['bytes'] or digest(file) != record['sha256']:
        raise ValueError('Update checksum mismatch: ' + name)
    return file


def wheel_path(name, package, version):
    path = PurePosixPath(name)
    if '\\' in name or ':' in name or path.is_absolute() or '..' in path.parts:
        raise ValueError('Unsafe wheel path: ' + name)
    allowed = PACKAGE_ROOTS[package] | {f'{package}-{version}.dist-info'}
    if path.parts and path.parts[0] in allowed:
        return Path('site', *path.parts)
    data = f'{package}-{version}.data'
    if len(path.parts) > 2 and path.parts[:2] == (data, 'scripts'):
        return Path('scripts', *path.parts[2:])
    raise ValueError('Unexpected wheel member: ' + name)


def extract_wheel(wheel, staging, package, version):
    with zipfile.ZipFile(wheel) as archive:
        entries = [(info, wheel_path(info.filename, package, version))
                   for info in archive.infolist() if not info.is_dir()]
        if not any(info.filename == f'{package}-{version}.dist-info/METADATA' for info, _ in entries):
            raise ValueError('Wheel metadata missing')
        if len({str(path) for _, path in entries}) != len(entries):
            raise ValueError('Duplicate wheel entries')
        for info, relative in entries:
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Symlink in wheel')
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open('wb') as output:
                shutil.copyfileobj(source, output, 4 * 1024 * 1024)


def install(root, folder, check=None):
    root, folder = Path(root).resolve(), Path(folder).resolve()
    python = root / 'runtime/python/python.exe'
    site = python.parent / 'Lib/site-packages'
    if not (root / 'app.py').is_file() or not python.is_file() or not site.is_dir():
        raise ValueError('Select the extracted AI-Cover-Lab folder containing Start-Cover.cmd.')
    for path in (root / 'runtime', python.parent, site, root / 'temp'):
        if path.is_symlink():
            raise ValueError('Refusing linked runtime or temporary folder')
    manifest = json.loads((folder / 'runtime-fix.json').read_text(encoding='utf-8'))
    if manifest['version'] != '0.1.1-beta' or manifest['versions'] != VERSIONS:
        raise ValueError('Unexpected runtime update version')
    if {item['package'] for item in manifest['wheels']} != set(VERSIONS) or len(manifest['wheels']) != 3:
        raise ValueError('Update must contain all three matching PyTorch packages')
    if {item['name'] for item in manifest['code']} != CODE_FILES or len(manifest['code']) != len(CODE_FILES):
        raise ValueError('Unexpected update code files')
    for item in manifest['code']:
        verified_file(folder / 'code', item)
    for wheel in manifest['wheels']:
        for part in wheel['parts']:
            print('Verifying ' + part['name'], flush=True)
            verified_file(folder.parent, part)
    if shutil.disk_usage(root).free < 20 * 1024**3:
        raise ValueError('At least 20 GiB free space is required for staging and rollback.')
    temporary = root / 'temp'
    temporary.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='runtime-update-', dir=temporary))
    moves, added = [], []
    try:
        for wheel in manifest['wheels']:
            print('Preparing official ' + wheel['package'] + ' runtime...', flush=True)
            joined = work / f'{wheel["package"]}.whl'
            with joined.open('wb') as output:
                for part in wheel['parts']:
                    with (folder.parent / part['name']).open('rb') as source:
                        shutil.copyfileobj(source, output, 4 * 1024 * 1024)
            if digest(joined) != wheel['sha256'] or joined.stat().st_size != wheel['bytes']:
                raise ValueError('Merged official wheel checksum mismatch')
            extract_wheel(joined, work / 'new', wheel['package'], VERSIONS[wheel['package']])
            joined.unlink()
        new_site = work / 'new/site'
        changes = [(new_site / name, site / name) for name in TOP_LEVEL if (new_site / name).exists()]
        changes += [(p, site / p.name) for p in new_site.glob('*.dist-info')]
        scripts = work / 'new/scripts'
        if scripts.is_dir():
            changes += [(p, python.parent / 'Scripts' / p.name) for p in scripts.iterdir()]
        changes += [(folder / 'code' / name, root / name) for name in sorted(CODE_FILES)]
        targets = {destination for _, destination in changes}
        for package in VERSIONS:
            for previous in site.glob(package + '-*.dist-info'):
                targets.add(previous)
        targets.add(root / 'RUNTIME-FIX.json')
        for i, path in enumerate(sorted(targets)):
            if path.is_symlink():
                raise ValueError('Refusing linked update target')
            if path.exists():
                backup = work / 'backup' / str(i)
                backup.parent.mkdir(exist_ok=True)
                path.rename(backup)
                moves.append((backup, path))
        for source, destination in changes:
            destination.parent.mkdir(parents=True, exist_ok=True)
            added.append(destination)
            if source.is_relative_to(work):
                source.rename(destination)
            else:
                shutil.copyfile(source, destination)
        info = root / 'RUNTIME-FIX.json'
        added.append(info)
        info.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        if check is None:
            print('Checking native runtime loading...', flush=True)
            env = os.environ.copy()
            env.update(PYTHONHOME=str(python.parent), PYTHONPATH=str(root),
                       PYTHONNOUSERSITE='1', PYTHONUTF8='1')
            result = subprocess.run([str(python), str(root / 'check_runtime.py')], cwd=root,
                                    env=env, capture_output=True, text=True, encoding='utf-8',
                                    errors='replace', timeout=180)
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            print(result.stdout, flush=True)
        else:
            check(root)
    except BaseException:
        for path in reversed(added):
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
        for backup, original in reversed(moves):
            backup.rename(original)
        raise
    finally:
        if work.resolve().parent != temporary.resolve() or not work.name.startswith('runtime-update-'):
            raise RuntimeError('Unsafe cleanup path')
        shutil.rmtree(work)
    print('Runtime update complete. Models, training data and songs were not modified.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--update', required=True, type=Path)
    args = parser.parse_args()
    install(args.root, args.update)
