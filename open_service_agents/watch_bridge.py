# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["yt-dlp[default,deno]==2026.10.26", "pillow==13.0.0"]
# ///
"""Constrain pinned watch-for-me without modifying its checkout."""
import math
from pathlib import Path
import sys


def configure(proc, ingest, error_type):
    flags=['--ignore-config','--no-cookies','--no-cookies-from-browser','--no-plugin-dirs',
           '--max-filesize','100M']
    # Both the normal and fallback downloader use these exact installed packages.
    proc.ytdlp_base=lambda:[sys.executable,'-m','yt_dlp',*flags]
    proc.ytdlp_latest_base=proc.ytdlp_base
    original=ingest.refusal
    def bounded(info,opts):
        if opts.cookies:
            return error_type('unsupported_url','Browser cookies are disabled in this integration.')
        duration=info.get('duration')
        if type(duration) not in (int,float) or not math.isfinite(duration) or not 0<duration<=180:
            return error_type('too_long','Use a video with a known full duration of at most three minutes.')
        return original(info,opts)
    ingest.refusal=bounded


def main():
    upstream=Path(sys.argv[1]).resolve()
    sys.path.insert(0,str(upstream.parent))
    from wfm import ingest, proc
    from wfm.types import WfmError
    from wfm.cli import main as run
    configure(proc,ingest,WfmError)
    return run(sys.argv[2:])


if __name__=='__main__':
    sys.exit(main())
