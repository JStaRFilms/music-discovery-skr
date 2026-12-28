"""Pinned CLAP assets. Network access is confined to the explicit download job."""
from __future__ import annotations

import hashlib
import shutil
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen

from .config import PRIMARY_MODEL_ID, PRIMARY_MODEL_REVISION

# SHA-256 of file contents, not HF's Git object IDs.
FILES = {
    'config.json': (635, '04733de73869ed861b469b275a0f31d04a7004f578234bcc3d080fd38da6c4db'),
    'merges.txt': (456318, '1ce1664773c50f3e0cc8842619a93edc4624525b728b188a9e0be33b7726adc5'),
    'preprocessor_config.json': (541, '9739f58296aa6f9ac18008fd0150fb2649bc554985fbde86d0a4041c882ac753'),
    'pytorch_model.bin': (776444665, 'b73c5e596fda5b29b522a1ab3f0842977fe2b147bf8b78c2ec5f7ae6267038a1'),
    'special_tokens_map.json': (280, '06e405a36dfe4b9604f484f6a1e619af1a7f7d09e34a8555eb0b77b66318067f'),
    'tokenizer.json': (2108774, 'dc239041d98de27ffc3975473a1a23e3db4c937b23c138c38bbc66588bd247e5'),
    'tokenizer_config.json': (1362, 'e2eb445cfdbf4711de620cbdf10478b0423950799e85652d9f28da47066ab86d'),
    'vocab.json': (798293, 'ed19656ea1707df69134c4af35c8ceda2cc9860bf2c3495026153a133670ab5e'),
}


def snapshot(cache: Path) -> Path:
    return cache / ('models--' + PRIMARY_MODEL_ID.replace('/', '--')) / 'snapshots' / PRIMARY_MODEL_REVISION


@lru_cache(maxsize=32)
def _digest(path: Path, mtime_ns: int, inode: int) -> str:
    # Avoid re-reading the weights for every status poll or query.
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def valid(path: Path, size: int, digest: str) -> bool:
    try:
        stat = path.stat()
        return stat.st_size == size and _digest(path, stat.st_mtime_ns, stat.st_ino) == digest
    except FileNotFoundError:
        return False


def partial_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def inspect(cache: Path) -> dict:
    root = snapshot(cache)
    verified = received = total = 0
    for name, (size, digest) in FILES.items():
        total += size
        if valid(root / name, size, digest):
            verified += size
        else:
            received += min(size, partial_size(root / (name + '.part')))
    return dict(model=PRIMARY_MODEL_ID, revision=PRIMARY_MODEL_REVISION, downloaded=verified == total,
                size_bytes=verified, downloaded_bytes=verified + received, total_bytes=total)


def download(cache: Path) -> None:
    root = snapshot(cache)
    root.mkdir(parents=True, exist_ok=True)
    status = inspect(cache)
    if shutil.disk_usage(root).free < status['total_bytes'] - status['downloaded_bytes']:
        raise OSError('Not enough disk space. Free up space and resume the download.')
    for name, (size, digest) in FILES.items():
        target = root / name
        if valid(target, size, digest):
            continue
        part = root / (name + '.part')
        offset = partial_size(part)
        if offset != size:
            url = f'https://huggingface.co/{PRIMARY_MODEL_ID}/resolve/{PRIMARY_MODEL_REVISION}/{name}'
            headers = {'Range': f'bytes={offset}-'} if 0 < offset < size else {}
            with urlopen(Request(url, headers=headers), timeout=45) as response:
                if response.status == 206:
                    if response.headers.get('Content-Range') != f'bytes {offset}-{size-1}/{size}':
                        raise ValueError('Unexpected download range. Please retry.')
                elif response.status == 200:
                    offset = 0  # Server ignored Range. Never append a full response.
                else:
                    raise OSError('Download unavailable. Check your connection and retry.')
                with part.open('ab' if offset else 'wb') as out:
                    while chunk := response.read(1024 * 1024):
                        if out.tell() + len(chunk) > size:
                            raise ValueError('Unexpected model file size. Please retry.')
                        out.write(chunk)
        if partial_size(part) < size:
            raise OSError('Download interrupted. Reconnect and resume.')
        if not valid(part, size, digest):
            part.unlink()
            raise ValueError(f'Checksum failed for {name}. Retry to replace this file.')
        part.replace(target)
