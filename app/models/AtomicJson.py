"""Atomic JSON persistence for application data."""
import json
import os
import stat
import tempfile
from pathlib import Path


def atomic_write_json(path, data, **json_options):
    """Write in the target directory and replace only after a successful flush."""
    path = Path(path)
    if path.is_symlink():
        raise OSError(f"Refusing to replace symbolic link: {path}")
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else None
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, **json_options)
            stream.flush()
            os.fsync(stream.fileno())
        if mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
