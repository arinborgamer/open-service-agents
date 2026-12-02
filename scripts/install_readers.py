"""Install pinned reader tools privately. Never copy browser sessions or install agent skills."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from open_service_agents import integrations


def run(args):
    subprocess.run([str(a) for a in args],check=True,timeout=900)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speech-models',action='store_true',help='Also cache the local Whisper tiny speech model.')
    args=parser.parse_args()
    if not shutil.which('git') or not shutil.which('uv'):
        raise SystemExit('Install git and uv first. No system packages were changed.')
    base=integrations.root()
    base.mkdir(parents=True,exist_ok=True)
    folders={'agent-reach':'agent-reach-source','watch-for-me':'watch-for-me','claude-eyes':'claude-eyes'}
    for tool in integrations.TOOLS:
        target=base/folders[tool['id']]
        if not target.exists():
            target.mkdir()
            run(['git','init',target])
            run(['git','-C',target,'remote','add','origin',tool['repository']+'.git'])
            run(['git','-C',target,'fetch','--depth','1','origin',tool['revision']])
            run(['git','-C',target,'checkout','--detach',tool['revision']])
        revision=subprocess.check_output(['git','-C',str(target),'rev-parse','HEAD'],text=True,timeout=20).strip()
        if revision!=tool['revision']:
            raise SystemExit(f'{tool["name"]} has a different revision. Existing files were preserved.')
        if tool['id']!='watch-for-me':
            folder='agent-reach-env' if tool['id']=='agent-reach' else 'eyes-env'
            env=base/folder
            if not env.exists():
                run(['uv','venv',env,'--python',sys.executable])
            python=env/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            run(['uv','pip','install','--python',python,target])
    run(['uv','run','--script',integrations.watch_script(),'doctor','--quick','--brief'])
    if args.speech_models:
        run(['uv','run','--script',Path(__file__).resolve().parents[1]/'open_service_agents'/'local_asr.py','--setup'])
    print('Pinned readers installed. No browser login, account access, background worker or agent-skill installation was performed.')


if __name__=='__main__':
    main()
