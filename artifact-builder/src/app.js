import {ingestBlob,ingestURL,ingestDOM,sha256} from './vfs.js';
import {readZip,DEFAULT_POLICY} from './zip.js';
import {buildAtlas,manuscriptCapsule} from './build.js';
import {BuildJobs} from './build-jobs.js';
import {PersistentSource} from './local-store.js';
import {trusted} from './installed.generated.js';
import {builderReport} from './substrate-report.js';
const $=id=>document.getElementById(id);
let pending=null,sourceDigest=null,sourceVfs=null,sourceArchive=null;const urls=[];
const hosted=location.pathname.startsWith('/artifact-builder/');
const retentionIds=["save-source","restore-source","clear-source","list-sources","retain-build","resume-job","list-jobs","erase-jobs"];
if(hosted){
 for(const id of ['source-retention','job-retention','url-ingestion'])$(id).hidden=true;
 $('hosted-warning').hidden=false;
 $('cancel').hidden=true;
}
const isRestricted=el=>hosted&&(retentionIds.includes(el.id)||el.id==='url-load');
function report(){return builderReport({vfs:sourceVfs,hosted});}
function showCapabilities(){$('substrate-capabilities').textContent=JSON.stringify(report(),null,2);}
showCapabilities();
function enforceLocal(){if(hosted)throw Error('Persistent browser storage and URL ingestion disabled at the shared Dash mount');}
function status(s){$('status').textContent=s;}
function resetDownloads(){for(const url of urls)URL.revokeObjectURL(url);urls.length=0;$('downloads').replaceChildren();}
function download(name,data,type){const a=document.createElement('a');const url=URL.createObjectURL(new Blob([data],{type}));urls.push(url);a.href=url;a.download=name;a.textContent=name;$('downloads').append(a);return a;}
async function busy(task){if(pending)return;pending=new AbortController();for(const b of document.querySelectorAll('button[data-action]'))b.disabled=true;try{await task(pending.signal);}catch(e){status('Refused: '+String(e.message).slice(0,350));}finally{pending=null;for(const b of document.querySelectorAll('button[data-action]'))b.disabled=isRestricted(b);$('build').disabled=!sourceVfs;$('export-capsule').disabled=!sourceArchive;}}
async function load(bytes){sourceVfs=null;sourceArchive=null;resetDownloads();$('build').disabled=true;$('inventory').replaceChildren();const digest=await sha256(bytes);const vfs=await readZip(bytes);showSource(vfs,bytes,digest);}
function showSource(vfs,bytes,digest){sourceVfs=vfs;sourceArchive=bytes;sourceDigest=digest;resetDownloads();$('inventory').replaceChildren();
 $('identity').textContent=sourceDigest;$('counts').textContent=vfs.list().length+' files · '+vfs.logicalBytes+' logical bytes · '+vfs.storedBytes+' stored bytes';
 for(const item of vfs.list()){const li=document.createElement('li');li.textContent=item.path+' · '+item.recipe.size+' B · '+item.recipe.sha256.slice(0,16)+'…';$('inventory').append(li);}showCapabilities();status('Source staged and hashed; installed build profile has not yet been checked.');}
$('upload').onclick=()=>busy(async()=>{const f=$('file').files[0];if(!f)throw Error('Choose a ZIP first');await load(await ingestBlob(f,DEFAULT_POLICY.archive));});
$('url-load').onclick=()=>busy(async signal=>{enforceLocal();sourceVfs=null;await load(await ingestURL($('url').value,DEFAULT_POLICY.archive,signal));});
$('manuscript-load').onclick=()=>busy(async()=>{const file=$('manuscript').files[0];if(!file)throw Error('Select a Markdoc file');const bytes=await ingestBlob(file,512*1024);await load(await manuscriptCapsule(ingestDOM($('embedded-capsule'),DEFAULT_POLICY.archive),bytes));});
$('export-capsule').onclick=()=>busy(async()=>{if(!sourceArchive)throw Error('No staged source');download('source-capsule.zip',sourceArchive,'application/zip').click();});
$('export-capabilities').onclick=()=>{download('substrate-report.json',JSON.stringify(report(),null,2)+'\n','application/json').click();};
$('embedded-load').onclick=()=>busy(async()=>{await load(ingestDOM($('embedded-capsule'),DEFAULT_POLICY.archive));});
$('cancel').onclick=()=>pending?.abort();
$('save-source').onclick=()=>busy(async()=>{enforceLocal();if(!sourceVfs||!sourceArchive)throw Error('Stage a source first');const store=await PersistentSource.open();try{await store.save(sourceVfs,sourceArchive,sourceDigest);status('Local source transaction committed. Not encrypted or independently backed up.');await refreshRoots(store);}finally{store.close();}});
$('restore-source').onclick=()=>busy(async()=>{enforceLocal();const store=await PersistentSource.open();try{const saved=await store.restore($('saved-roots').value||undefined);if(!saved)throw Error('No saved source');showSource(saved.vfs,saved.archive,saved.sourceDigest);status('Saved source recovered and independently compared to original ZIP.');}finally{store.close();}});
$('clear-source').onclick=()=>busy(async()=>{enforceLocal();if(!window.confirm('Erase all locally saved source capsules? Downloaded archives are unaffected.'))return;const store=await PersistentSource.open();try{await store.clear();status('Local saved sources erased. The currently staged memory copy is unchanged.');await refreshRoots(store);}finally{store.close();}});

function showResult(r){resetDownloads();download('deliverable.zip',r.zip,'application/zip');download('deliverable.intoto.json',JSON.stringify(r.statement,null,2)+'\n','application/json');download('sbom.cdx.json',r.files.get('META-INF/sbom.cdx.json'),'application/json');download('provenance.intoto.json',r.files.get('META-INF/provenance.intoto.json'),'application/json');$('output').textContent=r.statement.subject[0].digest.sha256;status('Derived archive ready. Unsigned self-observation only; no WeftMark acceptance or signature claimed.');}
async function refreshRoots(store){const select=$('saved-roots');select.replaceChildren(new Option('Last saved source',''));for(const r of await store.list())select.add(new Option(r.sourceDigest.slice(0,20)+' · '+r.domain.slice(0,8),r.id));}
async function refreshJobs(jobs){const select=$('saved-jobs'),previous=select.value;select.replaceChildren(new Option('Select retained job',''));for(const j of await jobs.list())select.add(new Option(j.phase+' · '+j.sourceDigest.slice(0,16)+' · '+j.id.slice(0,8),j.id));if([...select.options].some(o=>o.value===previous))select.value=previous;}
$('list-sources').onclick=()=>busy(async()=>{enforceLocal();const s=await PersistentSource.open();try{await refreshRoots(s);}finally{s.close();}});
$('build').onclick=()=>busy(async()=>{resetDownloads();status('Rendering with installed profile…');showResult(await buildAtlas(sourceVfs,sourceDigest));});
$('retain-build').onclick=()=>busy(async()=>{enforceLocal();checkSource();const s=await PersistentSource.open(),j=await BuildJobs.open();try{const saved=await s.save(sourceVfs,sourceArchive,sourceDigest);const id=await j.enqueue(saved.rootId,sourceDigest);await refreshJobs(j);$('saved-jobs').value=id;status('Retained job accepted; executing…');try{showResult(await j.run(id));}finally{await refreshJobs(j);await refreshRoots(s);}}finally{s.close();j.close();}});
function checkSource(){if(!sourceVfs||!sourceArchive)throw Error('Stage a source first');}
$('list-jobs').onclick=()=>busy(async()=>{enforceLocal();const j=await BuildJobs.open();try{await refreshJobs(j);}finally{j.close();}});
$('resume-job').onclick=()=>busy(async()=>{enforceLocal();const id=$('saved-jobs').value;if(!id)throw Error('Select retained job');const j=await BuildJobs.open();try{showResult(await j.run(id));}finally{await refreshJobs(j);j.close();}});
$('erase-jobs').onclick=()=>busy(async()=>{enforceLocal();if(!window.confirm('Erase all retained build jobs and local inbox history? Saved sources remain.'))return;const j=await BuildJobs.open();try{await j.eraseAll();await refreshJobs(j);status('Retained jobs erased.');}finally{j.close();}});
$('profile').textContent=trusted.profileDigest;$('builder-id').textContent=trusted.builderSourceDigest;
if('serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js',{scope:'./'}).then(()=>navigator.serviceWorker.ready).then(()=>{$('offline').textContent='Offline shell registered';}).catch(()=>{$('offline').textContent='Offline unavailable';});
