import {readFile,readdir,writeFile} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../../preservation-atlas'),capsule=join(root,'source-capsule');
const sha=b=>createHash('sha256').update(b).digest('hex');
async function walk(dir,prefix=''){const files=[];for(const d of await readdir(dir,{withFileTypes:true})){if(d.name==='node_modules')continue;const p=prefix+d.name; if(d.isDirectory())files.push(...await walk(join(dir,d.name),p+'/'));else if(d.isFile())files.push(p);else throw Error('unexpected source entry');}return files.sort();}
const source={};for(const name of await walk(capsule))source[name]=sha(await readFile(join(capsule,name)));
const assets={};for(const name of ['index.html','manifest.webmanifest','icon-192.png','icon-512.png','atlas.css','atlas.js','models.js','dom.js','keyboard.js'])assets[name]=(await readFile(join(root,name))).toString('base64');
const lock=JSON.parse(await readFile(resolve(here,'../package-lock.json'),'utf8'));
const deps=Object.entries(lock.packages).filter(([name,p])=>name&&p.version).map(([name,p])=>({name:name.replace(/^node_modules\//,''),version:p.version,integrity:p.integrity??null,scope:'build-toolchain'}));
const trusted={source,assets,dependencies:deps};trusted.profileDigest=sha(JSON.stringify(trusted));
await writeFile(resolve(here,'../src/installed.generated.js'),'// Generated trusted host profile\nexport const trusted='+JSON.stringify(trusted)+';\n');
