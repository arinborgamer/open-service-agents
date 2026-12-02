"""Private live-key staging. Activation is a separate adult-owner action."""
import argparse
import getpass
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from .account_setup import _settings_lock, save_private_settings
from .models import email


PAYMENT_KEYS = ('RAZORPAY_KEY_ID', 'RAZORPAY_KEY_SECRET', 'RAZORPAY_WEBHOOK_SECRET',
                'OSA_PAYMENT_MODE', 'OSA_LIVE_PAYMENTS', 'OSA_PUBLIC_URL')
CONFIRMATION = 'I AM THE ADULT MERCHANT OWNER AND APPROVE LIVE PAYMENTS'


def _settings(raw):
    values = {}
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        name, separator, value = line.partition('=')
        if not separator:
            raise ValueError('Private settings contain an invalid line.')
        name = name.strip()
        if name in values:
            raise ValueError('Remove duplicate settings before preparing live payments.')
        values[name] = value
    return values


def _digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def _payment_digest(settings):
    return _digest(json.dumps({key: settings.get(key) for key in PAYMENT_KEYS}, sort_keys=True))


def _public_url(value):
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or '').lower()
        port = parsed.port
        if (parsed.scheme != 'https' or parsed.username or parsed.password or parsed.query
                or parsed.fragment or parsed.path not in ('', '/') or port not in (None, 443)
                or not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', host)
                or '.' not in host or '..' in host):
            raise ValueError()
        if any(host == suffix or host.endswith('.' + suffix) for suffix in
               ('localhost', 'local', 'internal', 'test', 'invalid', 'trycloudflare.com',
                'ngrok.io', 'ngrok-free.app', 'localhost.run', 'localtest.me', 'nip.io', 'sslip.io')):
            raise ValueError()
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError()
        if any(not label or len(label) > 63 or label.startswith('-') or label.endswith('-')
               for label in host.split('.')):
            raise ValueError()
    except (ValueError, AttributeError):
        raise ValueError('Use a stable public HTTPS domain, without a temporary tunnel or local address.') from None
    return value.rstrip('/')


def _validate_changes(changes):
    if not isinstance(changes, dict) or set(changes) != set(PAYMENT_KEYS):
        raise ValueError('Pending live profile has unexpected or missing settings. Stage it again.')
    key_id = changes['RAZORPAY_KEY_ID']
    if not isinstance(key_id, str) or not re.fullmatch(r'rzp_live_[A-Za-z0-9]{1,100}', key_id):
        raise ValueError('Use a Razorpay LIVE key ID beginning rzp_live_.')
    for key, minimum in (('RAZORPAY_KEY_SECRET', 1), ('RAZORPAY_WEBHOOK_SECRET', 32)):
        value = changes[key]
        if (not isinstance(value, str) or not minimum <= len(value) <= 300 or not value.isascii()
                or not value.isprintable() or any(char.isspace() for char in value)):
            raise ValueError('Live secrets have an invalid length or contain whitespace/control characters.')
    if changes['OSA_PAYMENT_MODE'] != 'live' or changes['OSA_LIVE_PAYMENTS'] != 'false':
        raise ValueError('A pending live profile must keep live payments disabled.')
    _public_url(changes['OSA_PUBLIC_URL'])


def _separate_paths(runtime, pending):
    runtime, pending = Path(runtime), Path(pending)
    if runtime.resolve() == pending.resolve() or pending.is_symlink():
        raise ValueError('The pending profile must be a separate private file.')
    return runtime, pending


def stage(runtime, pending, key_id, key_secret, webhook_secret, public_url):
    """Save disabled pending keys only; make no provider request or runtime change."""
    runtime, pending = _separate_paths(runtime, pending)
    changes = dict(zip(PAYMENT_KEYS, (key_id, key_secret, webhook_secret,
                                    'live', 'false', _public_url(public_url))))
    _validate_changes(changes)
    with _settings_lock(runtime):
        baseline = _payment_digest(_settings(runtime.read_text(encoding='utf-8')))
    profile = {'version': 1, 'baseline': baseline, 'changes': changes}
    profile['integrity'] = _digest(json.dumps(profile, sort_keys=True))
    with _settings_lock(pending):
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=pending.parent,
                                             delete=False) as output:
                temporary = Path(output.name)
                json.dump(profile, output, indent=2)
                output.write('\n')
                output.flush()
                os.fsync(output.fileno())
            temporary.chmod(0o600)
            os.replace(temporary, pending)
        finally:
            if temporary and temporary.exists():
                temporary.unlink()


def _read_profile(pending):
    raw = pending.read_text(encoding='utf-8')

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Pending profile contains duplicate keys. Stage it again.')
            result[key] = value
        return result

    try:
        profile = json.loads(raw, object_pairs_hook=unique)
    except json.JSONDecodeError:
        raise ValueError('Pending profile is invalid. Stage it again.') from None
    if (not isinstance(profile, dict) or set(profile) != {'version', 'baseline', 'changes', 'integrity'}
            or type(profile['version']) is not int or profile['version'] != 1
            or not isinstance(profile['baseline'], str)):
        raise ValueError('Pending profile is invalid. Stage it again.')
    content = {key: value for key, value in profile.items() if key != 'integrity'}
    if profile['integrity'] != _digest(json.dumps(content, sort_keys=True)):
        raise ValueError('Pending profile changed after staging. Stage matching credentials again.')
    _validate_changes(profile['changes'])
    return profile, raw


def _delivery_settings(settings):
    if settings.get('OSA_MAIL_ENABLED') != 'true':
        raise ValueError('Delivery email is off. Review its queue and enable it separately before activation.')
    auth = settings.get('OSA_MAIL_AUTH', 'password')
    credential = 'OSA_MICROSOFT_CLIENT_ID' if auth == 'microsoft' else 'OSA_SMTP_PASSWORD'
    required = ('OSA_SMTP_HOST', 'OSA_SMTP_USER', 'OSA_FROM_EMAIL', credential)
    if auth not in ('password', 'microsoft') or any(not settings.get(key) for key in required):
        raise ValueError('Complete delivery email settings before activation.')
    email(settings['OSA_FROM_EMAIL'])
    email(settings['OSA_SMTP_USER'])
    host = settings['OSA_SMTP_HOST']
    if any(char.isspace() for char in host) or '/' in host:
        raise ValueError('Delivery SMTP host is invalid.')
    try:
        port = int(settings.get('OSA_SMTP_PORT', '587'))
        daily_limit = int(settings.get('OSA_MAIL_DAILY_LIMIT', '10'))
        if not 1 <= port <= 65535 or daily_limit < 1:
            raise ValueError()
    except ValueError:
        raise ValueError('Delivery SMTP port or daily limit is invalid.') from None


def _review(runtime, pending):
    profile, pending_raw = _read_profile(pending)
    runtime_raw = runtime.read_text(encoding='utf-8')
    settings = _settings(runtime_raw)
    if settings.get('OSA_PAYMENT_MODE', 'test') not in ('demo', 'test', 'live'):
        raise ValueError('The existing payment mode is invalid.')
    if _payment_digest(settings) != profile['baseline']:
        raise ValueError('Payment settings changed after staging. Stage current matching credentials again.')
    _delivery_settings(settings)
    changes = profile['changes']
    # Bind approval to both complete files; even an unrelated edit requires a fresh review.
    token = _digest(json.dumps([runtime_raw, pending_raw]))
    preview = {'review_token': token, 'current_mode': settings.get('OSA_PAYMENT_MODE', 'unset'),
               'next_mode': 'live', 'live_payments': 'on -> on' if settings.get('OSA_LIVE_PAYMENTS') == 'true' else 'off -> on',
               'public_url': changes['OSA_PUBLIC_URL'], 'credentials': 'live keys and webhook secret replaced (hidden)',
               'delivery': 'settings present; authentication and delivery not tested',
               'provider_approval': 'not checked; merchant owner must confirm with Razorpay',
               'other_settings': 'preserved; mail and model settings are not enabled or changed'}
    return changes, runtime_raw, preview


def preview(runtime, pending):
    runtime, pending = _separate_paths(runtime, pending)
    with _settings_lock(pending):
        return _review(runtime, pending)[2]


def activate(runtime, pending, *, review_token, owner_confirmation):
    """Owner-only local activation; caller must obtain a fresh explicit approval."""
    if owner_confirmation != CONFIRMATION:
        raise ValueError('Live activation requires the adult merchant owner’s explicit confirmation.')
    runtime, pending = _separate_paths(runtime, pending)
    with _settings_lock(pending):
        changes, runtime_raw, reviewed = _review(runtime, pending)
        if review_token != reviewed['review_token']:
            raise ValueError('Configuration changed since preview. Review it again before activation.')
        save_private_settings(runtime, {**changes, 'OSA_LIVE_PAYMENTS': 'true'},
                              'live-payment', expected_text=runtime_raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=('stage', 'preview', 'activate'), default='stage')
    args = parser.parse_args()
    runtime, pending = Path('.local/runtime.env'), Path('.local/live-payment-pending.json')
    print('For the adult merchant account operator. No provider request is made by this helper.')
    try:
        if args.action == 'stage':
            key_id = getpass.getpass('LIVE key ID (hidden): ').strip()
            key_secret = getpass.getpass('Matching LIVE key secret (hidden): ').strip()
            webhook_secret = getpass.getpass('Matching LIVE webhook secret, 32+ characters (hidden): ').strip()
            public_url = input('Stable public HTTPS address: ').strip()
            if input('Save a disabled pending profile? Type STAGE: ').strip() != 'STAGE':
                print('Nothing changed.')
                return
            stage(runtime, pending, key_id, key_secret, webhook_secret, public_url)
            print('Pending profile saved privately and disabled. Active runtime settings are unchanged.')
            print('Later, the adult owner can review: python -m open_service_agents.live_payment_setup preview')
        else:
            reviewed = preview(runtime, pending)
            print(json.dumps(reviewed, indent=2))
            print('Settings checks do not verify public reachability, key/secret pairing, webhook delivery,')
            print('merchant/KYC or international approval. Confirm these with Razorpay before activation.')
            if args.action == 'activate':
                print('This enables REAL collection after Studio restarts. It does not enable email or transfers.')
                print('Only the adult merchant owner may approve. Type exactly: ' + CONFIRMATION)
                activate(runtime, pending, review_token=reviewed['review_token'],
                         owner_confirmation=input('Confirmation: ').strip())
                print('Live settings saved with a private backup. Restart Studio to apply them.')
    except ValueError as exc:
        print(str(exc))
        raise SystemExit(1) from None
    except (OSError, EOFError, KeyboardInterrupt):
        print('Setup did not complete. Check configuration with the adult owner; no credentials are printed.')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
