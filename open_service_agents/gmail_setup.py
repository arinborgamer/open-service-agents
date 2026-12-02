"""Local masked Gmail setup, with authentication checks and disabled mail workers."""
import imaplib
from pathlib import Path
import re
import smtplib
import ssl
import threading

from .account_setup import save_private_settings
from .models import email


def credentials(address, password):
    address = email(address.strip())
    password = password.replace(' ', '')
    if not re.fullmatch(r'[A-Za-z0-9]{16}', password):
        raise ValueError('Enter the 16-character Google app password from App Passwords.')
    return address, password


class GmailConnectionError(OSError):
    """A sanitized diagnostic that identifies the failed connection stage."""


def verify(address, password):
    """Authenticate to both protocols without selecting a mailbox or sending mail."""
    context = ssl.create_default_context()
    try:
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=20) as client:
            client.starttls(context=context)
            client.login(address, password)
    except smtplib.SMTPAuthenticationError:
        raise GmailConnectionError(
            'Google rejected the email and app password. Use the Gmail mailbox address for the account that created this app password.'
        ) from None
    except (OSError, smtplib.SMTPException):
        raise GmailConnectionError('Could not connect securely to Gmail sending. Check your internet connection and retry.') from None
    try:
        with imaplib.IMAP4_SSL('imap.gmail.com', 993, ssl_context=context, timeout=20) as client:
            client.login(address, password)
    except imaplib.IMAP4.abort:
        raise GmailConnectionError('Sending login worked, but the secure inbox connection was interrupted. Retry when your connection is stable.') from None
    except imaplib.IMAP4.error:
        raise GmailConnectionError(
            'Sending login worked, but Gmail rejected inbox access. Check this account’s Gmail IMAP access before retrying.'
        ) from None
    except OSError:
        raise GmailConnectionError('Sending login worked, but the secure inbox connection failed. Check your internet and retry.') from None


class GmailSaveError(OSError):
    """Authentication succeeded, but private settings could not be saved."""


def connect(path, address, password):
    address, password = credentials(address, password)
    verify(address, password)
    settings = {
        'OSA_MAIL_AUTH': 'password',
        'OSA_FROM_EMAIL': address,
        'OSA_SMTP_USER': address,
        'OSA_SMTP_PASSWORD': password,
        'OSA_SMTP_HOST': 'smtp.gmail.com',
        'OSA_SMTP_PORT': '587',
        'OSA_IMAP_AUTH': 'password',
        'OSA_IMAP_USER': address,
        'OSA_IMAP_PASSWORD': password,
        'OSA_IMAP_HOST': 'imap.gmail.com',
        'OSA_IMAP_PORT': '993',
        'OSA_IMAP_FOLDER': 'INBOX',
        'OSA_MAIL_ENABLED': 'false',
        'OSA_IMAP_ENABLED': 'false',
    }
    try:
        save_private_settings(path, settings, 'gmail')
    except Exception:
        raise GmailSaveError('Gmail verified, but local settings could not be saved.') from None


def main():
    import tkinter as tk
    from tkinter import ttk
    import webbrowser
    from queue import Queue

    root = tk.Tk()
    root.title('sW1TE · Connect Gmail')
    root.geometry('530x370')
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=24)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Connect your Gmail', font=('Segoe UI', 18, 'bold')).pack(anchor='w')
    ttk.Label(frame, text='Create a Google app password with 2-Step Verification enabled.',
              wraplength=480).pack(anchor='w', pady=(10, 12))
    path = Path('.local/runtime.env')
    existing = dict(line.split('=', 1) for line in path.read_text(encoding='utf-8').splitlines()
                    if '=' in line and not line.lstrip().startswith('#'))
    address = tk.StringVar(value=existing.get('OSA_FROM_EMAIL', ''))
    password = tk.StringVar()
    ttk.Label(frame, text='Gmail address').pack(anchor='w')
    address_input = ttk.Entry(frame, textvariable=address, width=60)
    address_input.pack(fill='x', pady=(2, 10))
    ttk.Label(frame, text='Google app password · 16 characters').pack(anchor='w')
    password_input = ttk.Entry(frame, textvariable=password, show='●', width=60)
    password_input.pack(fill='x', pady=(2, 10))
    status = tk.StringVar(value='Verifies access and saves locally. Sending stays off.')
    ttk.Label(frame, textvariable=status, wraplength=480).pack(anchor='w', pady=(0, 10))
    result = Queue()
    busy = False

    def save():
        nonlocal busy
        if busy:
            return
        try:
            clean_address, clean_password = credentials(address.get(), password.get())
        except ValueError as error:
            status.set(str(error))
            return
        busy = True
        for control in (button, address_input, password_input):
            control.configure(state='disabled')
        status.set('Checking Gmail access…')

        def work():
            try:
                connect(path, clean_address, clean_password)
                result.put('saved')
            except GmailSaveError:
                result.put('save-failed')
            except GmailConnectionError as error:
                result.put(str(error))
            except Exception:
                result.put('authentication-failed')

        threading.Thread(target=work, daemon=True).start()

    def poll():
        nonlocal busy
        if not result.empty():
            success = result.get()
            busy = False
            for control in (button, address_input, password_input):
                control.configure(state='normal')
            if success == 'saved':
                password.set('')
                status.set('Gmail verified and saved. Sending and inbox syncing stay off until Studio is restarted and configured.')
            elif success == 'save-failed':
                status.set('Gmail verified, but saving failed. Close other setup windows and check local file access, then retry.')
            elif success == 'authentication-failed':
                status.set('Connection failed. Check your app password, account access and internet, then retry.')
            else:
                status.set(success)
        root.after(200, poll)

    def close():
        if busy:
            status.set('Please wait for the connection check to finish.')
        else:
            password.set('')
            root.destroy()

    button = ttk.Button(frame, text='Verify Gmail and save', command=save)
    button.pack(anchor='w')
    ttk.Button(frame, text='Open Google App Passwords',
               command=lambda: webbrowser.open('https://myaccount.google.com/apppasswords')).pack(anchor='w', pady=(8, 0))
    password_input.focus_set()
    root.protocol('WM_DELETE_WINDOW', close)
    root.after(200, poll)
    root.mainloop()


if __name__ == '__main__':
    main()
