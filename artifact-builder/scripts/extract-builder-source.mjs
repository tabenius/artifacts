import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {readZip} from '../src/zip.js';
import {verifyReleaseSet} from './verify.mjs';
const dir=process.env.ARTIFACT_OUTPUT,output=resolve(process.argv[2]||'');
if(!dir||!process.argv[2])throw Error('output and ARTIFACT_OUTPUT required');
await verifyReleaseSet(dir);
await mkdir(output,{recursive:false});
const vfs=await readZip(new Uint8Array(await readFile(join(dir,'builder-source-capsule.zip'))));
for(const file of vfs.list()){const target=join(output,file.path);await mkdir(dirname(target),{recursive:true});await writeFile(target,await vfs.read(file.path),{flag:'wx'});}
