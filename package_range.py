"""Build the small offline update from source and pinned upstream inputs."""
import hashlib
import json
import sys
import tarfile
import zipfile
from pathlib import Path

from update_range import CODE, WHEEL, SHA

ROOT = Path(__file__).resolve().parent
NAME = 'AI-Cover-Lab-Range-Update-v0.1.2'


def build(folder):
    wheel = folder / WHEEL
    source = folder / 'stretch.tar.gz'
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != SHA:
        raise ValueError('Wrong python-stretch wheel')
    if hashlib.sha256(source.read_bytes()).hexdigest() != 'df0b1e030ec34cfe3611626152c0236268251e644939154e499888d29b1f54e5':
        raise ValueError('Wrong python-stretch source distribution')
    nanobind = (folder / 'nanobind-LICENSE.txt').read_text(encoding='utf-8-sig')
    if 'Wenzel Jakob' not in nanobind or 'POSSIBILITY OF SUCH DAMAGE' not in nanobind:
        raise ValueError('Missing nanobind license')
    payload = {}
    for name in ('update-range.ps1', 'Update-Range.cmd', 'update_range.py', 'LICENSE', 'THIRD_PARTY.md'):
        payload[name] = (ROOT / name).read_bytes()
    payload['Update-Range.cmd'] = payload['Update-Range.cmd'].replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    payload[WHEEL] = wheel.read_bytes()
    notes = (ROOT / 'RELEASE_NOTES.md').read_text(encoding='utf-8').split('\n# v0.1.1-beta')[0]
    payload['README.txt'] = notes.encode('utf-8-sig')
    payload['LICENSES/nanobind.txt'] = nanobind.encode('utf-8')
    with tarfile.open(source) as archive:
        for path, name in [('LICENSE', 'python-stretch'), ('include/stretch/LICENSE.txt', 'Signalsmith-Stretch'),
                           ('include/stretch/dsp/LICENSE.txt', 'Signalsmith-DSP')]:
            payload[f'LICENSES/{name}.txt'] = archive.extractfile('python-stretch-0.3.1/' + path).read()
    hashes = {}
    for name in CODE:
        data = (ROOT / name).read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        payload['code/' + name] = data
    payload['range-update.json'] = json.dumps(hashes, indent=2).encode()
    target = folder / (NAME + '.zip')
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in payload.items():
            archive.writestr(NAME + '/' + name, data)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(payload)
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    (folder / 'SHA256SUMS.txt').write_text(f'{checksum}  {target.name}\n', encoding='ascii')
    (folder / 'notes.md').write_text(notes, encoding='utf-8')
    print(target.name, target.stat().st_size, checksum)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
