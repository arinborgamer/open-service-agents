"""Build static offline fonts from pinned Google Fonts sources; requires fonttools==4.68.0."""
import hashlib
import io
import json
from pathlib import Path
import urllib.parse
import urllib.request
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import version as fonttools_version

REVISION='7af0d90b4d532ffa4b041937b560c6df4e7b1e95'
ROOT=Path(__file__).resolve().parents[1]/'open_service_agents/assets/fonts'

def fetch(path):
    url='https://raw.githubusercontent.com/google/fonts/'+REVISION+'/'+urllib.parse.quote(path,safe='/')
    with urllib.request.urlopen(url,timeout=30) as response:
        content=response.read(8_000_001)
    if len(content)>8_000_000:raise ValueError('Font source too large.')
    return content,url

def main():
    if fonttools_version != '4.68.0':
        raise RuntimeError('Reproduce these fonts with fonttools==4.68.0.')
    ROOT.mkdir(parents=True,exist_ok=True)
    records=[]
    for family,directory,filename,extra in [('Manrope','manrope','Manrope[wght].ttf',{}),('SourceSerif4','sourceserif4','SourceSerif4[opsz,wght].ttf',{'opsz':14})]:
        content,url=fetch('ofl/'+directory+'/'+filename)
        license_content,license_url=fetch('ofl/'+directory+'/OFL.txt')
        (ROOT/(family+'-OFL.txt')).write_bytes(license_content)
        for weight,label in [(400,'Regular'),(700,'Bold')]:
            font=TTFont(io.BytesIO(content))
            instance=instantiateVariableFont(font,{'wght':weight,**extra},inplace=False,updateFontNames=True)
            destination=ROOT/(family+'-'+label+'.ttf');instance.save(destination)
            records.append({'file':destination.name,'source':url,'source_sha256':hashlib.sha256(content).hexdigest(),'sha256':hashlib.sha256(destination.read_bytes()).hexdigest(),'axes':{'wght':weight,**extra},'license':license_url})
    (ROOT/'PROVENANCE.json').write_text(json.dumps({'google_fonts_revision':REVISION,'build_dependency':'fonttools=='+fonttools_version,'fonts':records},indent=2),encoding='utf-8')
    print(json.dumps({'static_fonts':len(records),'directory':str(ROOT)}))

if __name__=='__main__':main()
