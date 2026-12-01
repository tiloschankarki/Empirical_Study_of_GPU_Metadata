"""Refresh the repository inventory from the current working tree."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'docs/repository-files.json'


def refresh():
    path = ROOT / MANIFEST
    manifest = json.loads(path.read_text())
    listing = subprocess.check_output(
        ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT
    )
    files = sorted({
        name for name in listing.decode('utf-8').split('\0')
        if name and name != MANIFEST and (ROOT / name).is_file()
    })
    manifest['files'] = {}
    for name in files:
        with (ROOT / name).open('rb') as stream:
            manifest['files'][name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    manifest['authored_markdown'] = sorted(
        (set(manifest['authored_markdown']) & set(files)) | {'docs/preprocessing.md', 'docs/reproduction.md'}
    )
    path.write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    refresh()
