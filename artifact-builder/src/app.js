import {ingestBlob,ingestURL,ingestDOM,sha256} from './vfs.js';
import {readZip,DEFAULT_POLICY} from './zip.js';
import {buildAtlas} from './build.js';
import {BuildJobs} from './build-jobs.js';
import {PersistentSource} from './local-store.js';
import {trusted} from './installed.generated.js';
import {browserSourceCapabilities,browserInboxCapabilities,buildJobCapabilities} from './capabilities.js';
const $=id=>document.getElementById(id);
$('substrate-capabilities').textContent=JSON.stringify([browserSourceCapabilities,browserInboxCapabilities,buildJobCapabilities],(_,v)=>typeof v==='bigint'?v.toString():v,2);
let pending=null,sourceDigest=null,sourceVfs=null,sourceArchive=null;const urls=[];
function status(s){$('status').textContent=s;}
function resetDownloads(){for(const url of urls)URL.revokeObjectURL(url);urls.length=0;$('downloads').replaceChildren();}
function download(name,data,type){const a=document.createElement('a');const url=URL.createObjectURL(new Blob([data],{type}));urls.push(url);a.href=url;a.download=name;a.textContent=name;$('downloads').append(a);}
async function busy(task){if(pending)return;pending=new AbortController();for(const b of document.querySelectorAll('button[data-action]'))b.disabled=true;try{await task(pending.signal);}catch(e){status('Refused: '+String(e.message).slice(0,350));}finally{pending=null;for(const b of document.querySelectorAll('button[data-action]'))b.disabled=false;$('build').disabled=!sourceVfs;}}
async function load(bytes){sourceVfs=null;sourceArchive=null;resetDownloads();$('build').disabled=true;$('inventory').replaceChildren();const digest=await sha256(bytes);const vfs=await readZip(bytes);showSource(vfs,bytes,digest);}
function showSource(vfs,bytes,digest){sourceVfs=vfs;sourceArchive=bytes;sourceDigest=digest;resetDownloads();$('inventory').replaceChildren();
 $('identity').textContent=sourceDigest;$('counts').textContent=vfs.list().length+' files · '+vfs.logicalBytes+' logical bytes · '+vfs.storedBytes+' stored bytes';
 for(const item of vfs.list()){const li=document.createElement('li');li.textContent=item.path+' · '+item.recipe.size+' B · '+item.recipe.sha256.slice(0,16)+'…';$('inventory').append(li);}status('Source staged and hashed; installed build profile has not yet been checked.');}
$('upload').onclick=()=>busy(async()=>{const f=$('file').files[0];if(!f)throw Error('Choose a ZIP first');await load(await ingestBlob(f,DEFAULT_POLICY.archive));});
$('url-load').onclick=()=>busy(async signal=>{sourceVfs=null;await load(await ingestURL($('url').value,DEFAULT_POLICY.archive,signal));});
$('embedded-load').onclick=()=>busy(async()=>{await load(ingestDOM($('embedded-capsule'),DEFAULT_POLICY.archive));});
$('cancel').onclick=()=>pending?.abort();
$('save-source').onclick=()=>busy(async()=>{if(!sourceVfs||!sourceArchive)throw Error('Stage a source first');const store=await PersistentSource.open();try{await store.save(sourceVfs,sourceArchive,sourceDigest);status('Local source transaction committed. Not encrypted or independently backed up.');await refreshRoots(store);}finally{store.close();}});
$('restore-source').onclick=()=>busy(async()=>{const store=await PersistentSource.open();try{const saved=await store.restore($('saved-roots').value||undefined);if(!saved)throw Error('No saved source');showSource(saved.vfs,saved.archive,saved.sourceDigest);status('Saved source recovered and independently compared to original ZIP.');}finally{store.close();}});
$('clear-source').onclick=()=>busy(async()=>{if(!window.confirm('Erase all locally saved source capsules? Downloaded archives are unaffected.'))return;const store=await PersistentSource.open();try{await store.clear();status('Local saved sources erased. The currently staged memory copy is unchanged.');await refreshRoots(store);}finally{store.close();}});

function showResult(r){resetDownloads();download('deliverable.zip',r.zip,'application/zip');download('deliverable.intoto.json',JSON.stringify(r.statement,null,2)+'\n','application/json');download('sbom.cdx.json',r.files.get('META-INF/sbom.cdx.json'),'application/json');download('provenance.intoto.json',r.files.get('META-INF/provenance.intoto.json'),'application/json');$('output').textContent=r.statement.subject[0].digest.sha256;status('Derived archive ready. Unsigned self-observation only; no WeftMark acceptance or signature claimed.');}
async function refreshRoots(store){const select=$('saved-roots');select.replaceChildren(new Option('Last saved source',''));for(const r of await store.list())select.add(new Option(r.sourceDigest.slice(0,20)+' · '+r.domain.slice(0,8),r.id));}
async function refreshJobs(jobs){const select=$('saved-jobs'),previous=select.value;select.replaceChildren(new Option('Select retained job',''));for(const j of await jobs.list())select.add(new Option(j.phase+' · '+j.sourceDigest.slice(0,16)+' · '+j.id.slice(0,8),j.id));if([...select.options].some(o=>o.value===previous))select.value=previous;}
$('list-sources').onclick=()=>busy(async()=>{const s=await PersistentSource.open();try{await refreshRoots(s);}finally{s.close();}});
$('build').onclick=()=>busy(async()=>{resetDownloads();status('Rendering with installed profile…');showResult(await buildAtlas(sourceVfs,sourceDigest));});
$('retain-build').onclick=()=>busy(async()=>{checkSource();const s=await PersistentSource.open(),j=await BuildJobs.open();try{const saved=await s.save(sourceVfs,sourceArchive,sourceDigest);const id=await j.enqueue(saved.rootId,sourceDigest);await refreshJobs(j);$('saved-jobs').value=id;status('Retained job accepted; executing…');try{showResult(await j.run(id));}finally{await refreshJobs(j);await refreshRoots(s);}}finally{s.close();j.close();}});
function checkSource(){if(!sourceVfs||!sourceArchive)throw Error('Stage a source first');}
$('list-jobs').onclick=()=>busy(async()=>{const j=await BuildJobs.open();try{await refreshJobs(j);}finally{j.close();}});
$('resume-job').onclick=()=>busy(async()=>{const id=$('saved-jobs').value;if(!id)throw Error('Select retained job');const j=await BuildJobs.open();try{showResult(await j.run(id));}finally{await refreshJobs(j);j.close();}});
$('erase-jobs').onclick=()=>busy(async()=>{if(!window.confirm('Erase all retained build jobs and local inbox history? Saved sources remain.'))return;const j=await BuildJobs.open();try{await j.eraseAll();await refreshJobs(j);status('Retained jobs erased.');}finally{j.close();}});
$('profile').textContent=trusted.profileDigest;$('builder-id').textContent=trusted.builderSourceDigest;
if('serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js',{scope:'./'}).then(()=>navigator.serviceWorker.ready).then(()=>{$('offline').textContent='Offline shell registered';}).catch(()=>{$('offline').textContent='Offline unavailable';});
