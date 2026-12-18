import {renderDocument,escapeHTML} from '../../preservation-atlas/source-capsule/src/content/markdoc-ragbaz.js';
import {LAB_IDS} from '../../preservation-atlas/source-capsule/src/content/preservation-models.js';
import {trusted} from './installed.generated.js';
import {sha256,utf8,text,check} from './vfs.js';
import {readZip,writeZip} from './zip.js';
import {json,packageEvidence,archiveStatement} from './evidence.js';
const decode=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const ENTRY='demo/preservation/atlas.md';
// Repackage verified embedded inputs with one explicitly selected manuscript.
export async function manuscriptCapsule(embedded,manuscript){
 check(manuscript instanceof Uint8Array&&manuscript.length<=512*1024,'manuscript exceeds profile budget');
 text(manuscript);
 const vfs=await readZip(embedded),list=vfs.list();
 check(JSON.stringify(list.map(x=>x.path))===JSON.stringify(Object.keys(trusted.source).sort()),'embedded capsule does not match installed profile');
 const files=new Map();
 for(const item of list){check(item.recipe.sha256===trusted.source[item.path],'embedded capsule input mismatch');files.set(item.path,item.path===ENTRY?manuscript.slice():await vfs.read(item.path));}
 return writeZip(files);
}
export async function buildAtlas(vfs,sourceDigest){
 const list=vfs.list(),expected=Object.keys(trusted.source).sort();
 check(JSON.stringify(list.map(x=>x.path))===JSON.stringify(expected),'source capsule file set differs from installed profile');
 const inputs=[];
 for(const item of list){const path=item.path,digest=item.recipe.sha256;
  check(path===ENTRY||digest===trusted.source[path],'unsupported changed source: '+path);
  inputs.push({path,sha256:digest,size:item.recipe.size,kind:path==='package-lock.json'?'derived':path==='capsule.json'?'declared-metadata':'source'});
 }
 const bytes=await vfs.read(ENTRY);check(bytes.length<=512*1024,'manuscript exceeds profile budget');
 const source=text(bytes),result=await renderDocument(source,{labs:LAB_IDS});check(result.clean,'Markdoc validation failed: '+result.diagnostics.join('; ').slice(0,2000));
 const nav=result.headings.filter(h=>h.level===2).map(h=>'<a href="#'+h.id+'">'+escapeHTML(h.text)+'</a>').join('');
 const template=text(decode(trusted.assets['index.html']));
 check(template.includes('<article>')&&template.includes('</article>'),'installed template invalid');
 const html=template.replace(/(<nav aria-label="Chapters"><strong>[^<]*<\/strong>)[\s\S]*?(<\/nav>)/,(_,start,end)=>start+nav+end).replace(/<article>[\s\S]*?<\/article>/,()=>result.html);
 const files=new Map([['index.html',utf8(html)],['atlas.md',bytes]]);
 for(const name of ['manifest.webmanifest','icon-192.png','icon-512.png','atlas.css','atlas.js','models.js','dom.js','keyboard.js'])files.set(name,decode(trusted.assets[name]));
 const hashes={};for(const [name,b] of files)hashes[name]=await sha256(b);
 const sw=text(await vfs.read('demo/preservation/sw.js')),workerTemplate=await sha256(utf8(sw));
 const release=await sha256(utf8(JSON.stringify({files:hashes,workerTemplate})));
 files.set('release.json',json({schema:'ragbaz.educational-artifact/1',release,source_sha256:hashes['atlas.md'],worker_template_sha256:workerTemplate,files:hashes}));
 hashes['release.json']=await sha256(files.get('release.json'));
 files.set('sw.js',utf8(sw.replace('/*RELEASE*/null',JSON.stringify(release)).replace('/*ASSETS*/{}',JSON.stringify(hashes))));
 const evidence=await packageEvidence(files,inputs,{profile:'atlas-markdoc/1',installed_profile_sha256:trusted.profileDigest,builder_source_sha256:trusted.builderSourceDigest,source_archive_sha256:sourceDigest,dependencies:trusted.dependencies,method:'installed renderer; pinned runtime assets; no uploaded code execution'});
 const zip=await writeZip(files);
 return {zip,files,evidence,statement:await archiveStatement(zip,evidence,sourceDigest)};
}
