"""Private settings writer shared by owner-controlled setup windows."""
from contextlib import contextmanager
import time
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid


@contextmanager
def _settings_lock(path):
    """Serialize setup windows using an OS lock released even if a process exits."""
    with path.with_name(path.name + '.lock').open('a+b') as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b'0')
            handle.flush()
        deadline = time.monotonic() + 10
        while True:
            try:
                handle.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Another setup is saving. Try again shortly.') from None
                time.sleep(0.05)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def save_private_settings(path, changes, label, *, expected_text=None):
    """Back up and atomically replace selected keys in the private runtime file."""
    path = Path(path)
    with _settings_lock(path):
        original = path.read_text(encoding='utf-8')
        if expected_text is not None and original != expected_text:
            raise ValueError('Private settings changed since review. Review them again before saving.')
        remaining = dict(changes)
        lines = []
        for line in original.splitlines():
            name, separator, _ = line.partition('=')
            if separator and name.strip() in changes:
                name = name.strip()
                if name in remaining:
                    lines.append(name + '=' + remaining.pop(name))
            else:
                lines.append(line)
        lines.extend(name + '=' + value for name, value in remaining.items())
        backup = path.parent / 'backups'
        backup.mkdir(exist_ok=True)
        shutil.copy2(path, backup / ('runtime-before-' + label + '-setup-' + uuid.uuid4().hex + '.env'))
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
                temporary = Path(output.name)
                output.write('\n'.join(lines) + '\n')
            os.replace(temporary, path)
        finally:
            if temporary and temporary.exists():
                temporary.unlink()
