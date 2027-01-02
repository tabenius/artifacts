#!/usr/bin/env python3
"""Build a self-contained Creator HTML and its integrity manifest. Standard library only."""
from pathlib import Path
import re, json, zipfile, hashlib
root=Path(__file__).parent
html=(root/'index.html').read_text(encoding='utf-8')
contracts=(root/'src/contracts.mjs').read_text(encoding='utf-8').replace('export const ','const ').replace('export function ','function ')
midi=(root/'src/midi-import.mjs').read_text(encoding='utf-8').replace('export function ','function ')
app=(root/'src/app.mjs').read_text(encoding='utf-8')
app=re.sub(r'^import .*? from [\'"]\./contracts\.mjs[\'"];\n','',app,count=1)
app=app.replace("import {parseStandardMidi,polyphonyDocument,flattenedPolyphonicNotes} from './midi-import.mjs';\n", '')
assert not app.startswith('import '), 'unexpected module import'
assert '<script type="module" src="./src/app.mjs"></script>' in html
html=html.replace('<script type="module" src="./src/app.mjs"></script>', '<script>\n'+contracts+'\n'+midi+'\n'+app+'\n</script>')
(root/'creator-offline.html').write_text(html,encoding='utf-8')
manifest={"schema":"ragbaz.creator-artifact-manifest/v1","artifact":"RAGBAZ Creator / Seedling v0.2","files":{}}
for f in sorted(root.rglob('*')):
 if f.is_file() and f.name!='manifest.sha256.json' and '__pycache__' not in str(f) and not f.name.endswith('.png'):
  manifest['files'][str(f.relative_to(root))]={'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bytes':f.stat().st_size}
(root/'manifest.sha256.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
output=root.parent/'ragbaz-creator-seedling-v0.2.zip'
with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for f in sorted(root.rglob('*')):
  if f.is_file() and '__pycache__' not in str(f) and not f.name.endswith('.png'):
   info=zipfile.ZipInfo('creator-seedling-v0.2/'+str(f.relative_to(root)),date_time=(2027,1,2,12,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,f.read_bytes())
print('Created',output,output.stat().st_size,'bytes; files',len(manifest['files'])+1)
