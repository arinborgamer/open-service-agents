"""Account-owner-run artwork credentials. No requests, subscriptions or billing changes."""
import getpass
import re
from .account_setup import save_private_settings


def save_credentials(path, account, token, *, free_plan_confirmed=False):
    if not isinstance(account,str) or not re.fullmatch(r'[a-fA-F0-9]{32}',account):
        raise ValueError('Use the 32-character Cloudflare account ID.')
    if not isinstance(token,str) or not 20<=len(token)<=500 or not re.fullmatch(r'[A-Za-z0-9_-]+',token):
        raise ValueError('Check the Cloudflare API token.')
    if type(free_plan_confirmed) is not bool:
        raise ValueError('Confirm the Cloudflare plan using the checkbox.')
    save_private_settings(path, {'OSA_CLOUDFLARE_ACCOUNT_ID': account,
                                 'OSA_CLOUDFLARE_API_TOKEN': token,
                                 'OSA_CLOUDFLARE_FREE_CONFIRMED':str(free_plan_confirmed).lower()}, 'artwork')


def command_line():
    print('Optional artwork setup — for the Cloudflare account owner.')
    print('Use an account-scoped token with Workers AI access. Do not enter payment or bank information.')
    print('This only saves credentials privately. It does not upgrade a plan or generate an image.')
    try:
        account=getpass.getpass('Cloudflare account ID (hidden): ').strip()
        token=getpass.getpass('Cloudflare Workers AI API token (hidden): ').strip()
        free_plan=input('If this account uses Workers Free, type FREE; otherwise press Enter: ').strip()=='FREE'
        if input('Save privately? Type SAVE: ').strip()!='SAVE':
            print('Nothing changed.');return
        save_credentials('.local/runtime.env',account,token,free_plan_confirmed=free_plan)
        print('Saved. Restart Studio before requesting artwork. Review provider quota and generated images.')
    except (ValueError,OSError,EOFError,KeyboardInterrupt):
        print('Setup not completed. Check credential formats and file access.');raise SystemExit(1) from None


def window(initial_account=''):
    import tkinter as tk
    from tkinter import ttk
    from pathlib import Path

    runtime=Path('.local/runtime.env')
    if not initial_account and runtime.exists():
        for line in runtime.read_text(encoding='utf-8').splitlines():
            name,separator,value=line.partition('=')
            if separator and name.strip()=='OSA_CLOUDFLARE_ACCOUNT_ID':
                initial_account=value.strip()
                break
    root=tk.Tk()
    root.title('sW1TE · Connect Cloudflare Images')
    root.geometry('700x440')
    root.minsize(620,420)
    panel=ttk.Frame(root,padding=24)
    panel.pack(fill='both',expand=True)
    ttk.Label(panel,text='Connect Cloudflare Images',font=('Segoe UI',19,'bold')).pack(anchor='w')
    ttk.Label(panel,text='Paste here with Ctrl+V. Your token stays hidden and is saved only on this computer.',wraplength=640).pack(anchor='w',pady=(12,16))
    ttk.Label(panel,text='Account ID').pack(anchor='w')
    account=ttk.Entry(panel)
    account.insert(0,initial_account)
    account.pack(fill='x',pady=(4,12))
    ttk.Label(panel,text='Workers AI API token').pack(anchor='w')
    value=tk.StringVar()
    token=ttk.Entry(panel,textvariable=value,show='•')
    token.pack(fill='x',pady=(4,4))
    count=tk.StringVar(value='No token entered yet.')
    ttk.Label(panel,textvariable=count).pack(anchor='w')
    value.trace_add('write',lambda *_:count.set('Token entered: '+str(len(value.get()))+' characters.' if value.get() else 'No token entered yet.'))
    free=tk.BooleanVar(value=False)
    ttk.Checkbutton(panel,text='I checked that this account uses Workers Free.',variable=free).pack(anchor='w',pady=(12,4))
    result=tk.StringVar(value='Saving does not create a token, change billing or generate an image.')
    ttk.Label(panel,textvariable=result,wraplength=640).pack(anchor='w',pady=(8,12))

    def save():
        try:
            save_credentials(runtime,account.get().strip(),value.get().strip(),free_plan_confirmed=free.get())
        except ValueError as exc:
            result.set(str(exc))
            return
        except OSError:
            result.set('Could not save. Check access to the local settings file and try again.')
            return
        value.set('')
        result.set('Saved privately. No image generated. Your account plan and billing are unchanged.')

    ttk.Button(panel,text='Save privately',command=save).pack(anchor='w')
    token.focus_set()
    root.mainloop()


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli',action='store_true',help='Use the older hidden console prompts.')
    parser.add_argument('--account',default='',help='Prefill the non-secret Cloudflare Account ID.')
    args=parser.parse_args()
    if args.cli:command_line()
    else:window(args.account)


if __name__=='__main__':main()
