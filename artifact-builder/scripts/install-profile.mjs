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
const repo=resolve(root,'..');
// Explicit build-input selection works even when extracted from a source ZIP.
const paths=['artifact-builder/package.json','artifact-builder/package-lock.json','artifact-builder/build-deps.json','artifact-builder/README.md','artifact-builder/.gitignore','.github/workflows/artifact-builder.yml'];
for(const sub of ['src','scripts','web','contracts','tests','docs']){
 for(const p of await walk(join(repo,'artifact-builder',sub)))if(p!=='installed.generated.js')paths.push('artifact-builder/'+sub+'/'+p);
}
for(const p of Object.keys(source))paths.push('preservation-atlas/source-capsule/'+p);
const builderInputs=[];
for(const path of paths.sort()){const bytes=await readFile(join(repo,path));builderInputs.push({path,kind:path.endsWith('package-lock.json')?'derived':path.includes('/contracts/vendor/')?'vendored-source':'source',sha256:sha(bytes),size:bytes.length});}
for(const [name,value] of Object.entries(assets))builderInputs.push({path:'preservation-atlas/'+name,kind:'derived',sha256:sha(Buffer.from(value,'base64')),size:Buffer.from(value,'base64').length});
builderInputs.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
const trusted={source,assets,dependencies:deps,builderInputs,builderSourceDigest:sha(JSON.stringify(builderInputs))};trusted.profileDigest=sha(JSON.stringify(trusted));
await writeFile(resolve(here,'../src/installed.generated.js'),'// Generated trusted host profile\nexport const trusted='+JSON.stringify(trusted)+';\n');
