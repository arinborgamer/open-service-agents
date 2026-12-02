# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["faster-whisper==1.2.1", "yt-dlp[default,deno]==2026.10.26"]
# ///
"""Small local Whisper fallback for Windows. No cloud APIs or browser cookies."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',nargs='?')
    parser.add_argument('--setup',action='store_true')
    args=parser.parse_args()
    from faster_whisper import WhisperModel
    from huggingface_hub.constants import HF_HUB_CACHE
    snapshots=Path(HF_HUB_CACHE)/'models--Systran--faster-whisper-tiny'/'snapshots'
    cached=[p for p in snapshots.glob('*') if all((p/name).is_file() for name in ('model.bin','config.json','tokenizer.json'))]
    model_source=str(sorted(cached,key=lambda p:p.stat().st_mtime)[-1]) if cached else 'tiny'
    model=WhisperModel(model_source,device='cpu',compute_type='int8',cpu_threads=2,num_workers=1,
                       local_files_only=not args.setup)
    if args.setup:
        print(json.dumps({'model':'Whisper tiny','ready':True}));return
    if not args.input:
        parser.error('Supply an input video.')
    with tempfile.TemporaryDirectory(prefix='osa-local-speech-') as directory:
        directory=Path(directory)
        source=Path(args.input)
        if not source.is_file():
            from yt_dlp import YoutubeDL
            from yt_dlp.globals import plugin_dirs
            plugin_dirs.value=[]
            def duration_limit(info,*,incomplete=False):
                if incomplete:
                    return None
                duration=info.get('duration')
                if type(duration) not in (int,float) or not 0<duration<=180:
                    return 'Only known-duration videos up to three minutes are accepted.'
                return None
            def size_limit(status):
                if status.get('downloaded_bytes',0)>100_000_000:
                    raise ValueError('Audio download exceeded its size limit.')
            options={'format':'bestaudio/best','outtmpl':str(directory/'audio.%(ext)s'),
                     'noplaylist':True,'quiet':True,'no_warnings':True,'socket_timeout':15,'retries':0,
                     'extractor_retries':0,'max_filesize':100_000_000,'match_filter':duration_limit,
                     'progress_hooks':[size_limit],'plugin_dirs':[],'cachedir':False,
                     'cookiefile':None,'cookiesfrombrowser':None}
            # Python API construction does not load yt-dlp's user CLI config.
            with YoutubeDL(options) as downloader:
                info=downloader.extract_info(args.input,download=True)
                if not isinstance(info,dict):
                    raise ValueError('No permitted audio was downloaded.')
                source=Path(downloader.prepare_filename(info))
                if not source.resolve().is_relative_to(directory.resolve()) or not source.is_file():
                    raise ValueError('Audio download unavailable.')
        wav=directory/'speech.wav'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(source),'-t','180',
                        '-ar','16000','-ac','1',str(wav)],check=True,timeout=90,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        segments,info=model.transcribe(str(wav),beam_size=1,vad_filter=False,condition_on_previous_text=False)
        rows=[]
        for segment in segments:
            rows.append({'start':round(segment.start,2),'end':round(segment.end,2),'text':segment.text.strip()})
        print(json.dumps({'model':'Whisper tiny (local CPU)','language':info.language,'segments':rows},ensure_ascii=True))


if __name__=='__main__':
    main()
