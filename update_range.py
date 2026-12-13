"""Install the offline pitch-matching update on an existing Windows installation."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

CODE = ('app.py', 'audio_workflow.py', 'range_match.py', 'test_range_match.py')
WHEEL = 'python_stretch-0.3.1-cp310-cp310-win_amd64.whl'
SHA = '57d24349abca94f112cd9750bade42a7eacfdd966313497ddbc1b2a8868ebb01'
PACKAGES = ('python_stretch', 'python_stretch-0.3.1.dist-info')


def install(root, bundle):
    python = root / 'runtime/python/python.exe'
    site = python.parent / 'Lib/site-packages'
    if not python.samefile(sys.executable) or sys.version_info[:2] != (3, 10) or sys.maxsize < 2**32:
        raise RuntimeError('Select an installed Python 3.10 x64 offline build.')
    manifest = json.loads((bundle / 'range-update.json').read_text(encoding='utf-8'))
    if set(manifest) != set(CODE):
        raise ValueError('Unexpected update files')
    for name in CODE:
        path = bundle / 'code' / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[name]:
            raise ValueError('Checksum mismatch: ' + name)
    wheel = bundle / WHEEL
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != SHA:
        raise ValueError('Invalid python-stretch wheel')
    env = dict(os.environ, PYTHONHOME=str(python.parent), PYTHONPATH=str(root),
               PYTHONUTF8='1', PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
    def check(*args):
        subprocess.run([str(python), '-B', *args], cwd=root, env=env, check=True, timeout=180)

    print('Checking installed runtime...', flush=True)
    try:
        check('-c', 'import lab_env, torch, scipy, soxr, soundfile')
    except subprocess.CalledProcessError:
        raise RuntimeError('Check your base installation. For fbgemm.dll apply v0.1.1-beta first.') from None

    temp = root / 'temp'
    temp.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=temp, prefix='range-update-'))
    backup = work / 'backup'
    backup.mkdir()
    previous, added = [], []
    try:
        with zipfile.ZipFile(wheel) as archive:
            # Only the pinned upstream wheel is extracted, never an arbitrary user ZIP.
            archive.extractall(work / 'wheel')
        changes = [(work / 'wheel' / name, site / name) for name in PACKAGES]
        changes += [(bundle / 'code' / name, root / name) for name in CODE]
        for src, dst in changes:
            if dst.exists():
                saved = backup / dst.name
                dst.rename(saved)
                previous.append((saved, dst))
            added.append(dst)
            if src.is_dir():
                src.rename(dst)
            else:
                shutil.copyfile(src, dst)
        check('-c', 'import lab_env, range_match, audio_workflow; '
              'from pathlib import Path; compile(Path("app.py").read_bytes(), "app.py", "exec")')
        check('-m', 'unittest', 'test_range_match')
    except BaseException:
        print('Restoring original files. Backup location:', backup, flush=True)
        for dst in reversed(added):
            if dst.exists():
                dst.rename(work / dst.name)
        for saved, dst in reversed(previous):
            saved.rename(dst)
        shutil.rmtree(work)
        raise
    shutil.rmtree(work)


if __name__ == '__main__':
    install(Path(sys.argv[1]).resolve(), Path(__file__).resolve().parent)
