"""Owner-run private Razorpay TEST configuration. Never enables live collection."""
import getpass
from contextlib import contextmanager
import time
import os
from pathlib import Path
import re
import shutil
import tempfile
import uuid


def save_test_keys(path, key_id, key_secret, webhook_secret):
    if not re.fullmatch(r'rzp_test_[A-Za-z0-9]+', key_id):
        raise ValueError('Use a Razorpay TEST key ID beginning rzp_test_.')
    for label, value, minimum in [('API secret', key_secret, 1), ('webhook secret', webhook_secret, 32)]:
        if not isinstance(value, str) or not minimum <= len(value) <= 300 or not value.isascii() or not value.isprintable() or any(c.isspace() for c in value):
            raise ValueError(label + ' has an invalid length or contains whitespace/control characters.')
    changes = {'RAZORPAY_KEY_ID': key_id, 'RAZORPAY_KEY_SECRET': key_secret,
               'RAZORPAY_WEBHOOK_SECRET': webhook_secret, 'OSA_PAYMENT_MODE': 'test', 'OSA_LIVE_PAYMENTS': 'false'}
    save_private_settings(path, changes, 'payment')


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


def main():
    print('Razorpay test setup — for the adult merchant account operator.')
    print('Complete merchant/bank checks directly in Razorpay. Do not enter bank details here.')
    print('This saves TEST keys privately. It does not enable live payments or verify provider approval.')
    try:
        key_id = getpass.getpass('Test key ID (hidden): ').strip()
        key_secret = getpass.getpass('Test key secret (hidden): ').strip()
        webhook_secret = getpass.getpass('Matching test webhook secret, at least 32 characters (hidden): ').strip()
        if input('Save locally in test mode? Type SAVE: ').strip() != 'SAVE':
            print('Nothing changed.')
            return
        save_test_keys('.local/runtime.env', key_id, key_secret, webhook_secret)
        print('Test keys saved. Restart Studio, then verify the provider checkout and webhook.')
        print('Live payments remain off. No payment request was made.')
    except (ValueError, OSError, EOFError, KeyboardInterrupt) as exc:
        print('Setup was not completed. Check the test key formats and private configuration permissions.')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
