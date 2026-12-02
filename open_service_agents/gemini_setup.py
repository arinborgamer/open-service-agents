"""Private Gemini key entry. Metadata checks do not generate content or verify quota."""
from . import gemini
from .account_setup import save_private_settings


def save_credentials(path, key):
    gemini.credential(key)
    save_private_settings(path, {'OSA_GEMINI_API_KEY': key, 'OSA_GEMINI_MODEL': gemini.WRITER_MODEL,
                                 'OSA_GEMINI_IMAGES_ENABLED': 'false'}, 'gemini')


def main():
    import threading
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title('sW1TE · Connect Gemini')
    root.geometry('680x360')
    root.minsize(580, 340)
    panel = ttk.Frame(root, padding=24)
    panel.pack(fill='both', expand=True)
    ttk.Label(panel, text='Connect Gemini privately', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
    ttk.Label(panel, text='Enter a replacement API key. Keep it out of chat and screenshots.', wraplength=610).pack(anchor='w', pady=(12, 14))
    ttk.Label(panel, text='Gemini API key').pack(anchor='w')
    field = ttk.Entry(panel, show='•')
    field.pack(fill='x', pady=(4, 12))
    confirmed = tk.BooleanVar(value=False)
    check = ttk.Checkbutton(panel, variable=confirmed, text='I checked this project’s billing tier and usage limits in AI Studio.')
    check.pack(anchor='w')
    message = tk.StringVar(value='Checks model access only. No writing or image generation. Paid images stay off.')
    ttk.Label(panel, textvariable=message, wraplength=610).pack(anchor='w', pady=14)
    busy = False

    def finish(error):
        nonlocal busy
        busy = False
        button.state(['!disabled'])
        field.state(['!disabled'])
        check.state(['!disabled'])
        field.delete(0, 'end')
        message.set(error or 'Key checked and saved. Restart Studio, then choose Gemini. Generation quota is not yet tested; images stay off.')

    def save():
        nonlocal busy
        if busy:
            return
        if not confirmed.get():
            message.set('Check the project’s billing tier and usage limits first.')
            return
        try:
            key = gemini.credential(field.get().strip())
        except ValueError:
            message.set('Enter the replacement API key, without spaces.')
            return
        busy = True
        button.state(['disabled'])
        field.state(['disabled'])
        check.state(['disabled'])
        message.set('Checking model access. No generation request is being made…')

        def work():
            try:
                gemini.verify_key(key)
                save_credentials('.local/runtime.env', key)
                error = None
            except ValueError as exc:
                error = str(exc)
            except Exception:
                error = 'Could not save the connection. Check local file access and retry.'
            root.after(0, lambda: finish(error))

        threading.Thread(target=work, daemon=True).start()

    button = ttk.Button(panel, text='Check key and save', command=save)
    button.pack(anchor='w')
    root.protocol('WM_DELETE_WINDOW', lambda: None if busy else root.destroy())
    field.focus_set()
    root.mainloop()


if __name__ == '__main__':
    main()
