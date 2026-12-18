import {buildJobCapabilities} from './capabilities.js';
// Local-only, explicitly retained jobs. Web Locks fences execution across
// tabs; no elapsed-time lease, remote claim, automatic replay or auto-ack.
import {openLocalDatabase,transact,request,PersistentSource} from './local-store.js';
import {inboxStores,receiveInTransaction,recordInTransaction} from './browser-inbox.js';
import {check,sha256,text} from './vfs.js';
import {readZip,DEFAULT_POLICY} from './zip.js';
import {buildAtlas} from './build.js';
import {trusted} from './installed.generated.js';
const plugin='atlas-builder',dbName='ragbaz-builder-source-v1';
const digest=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
export class BuildJobs{
 get capabilities(){return buildJobCapabilities;}
 #db;#name;
 constructor(db,name){this.#db=db;this.#name=name;}
 static async open(name=dbName){return new BuildJobs(await openLocalDatabase(name),name);}
 close(){this.#db.close();}
 async enqueue(rootId,sourceDigest){
  check(digest(sourceDigest)&&typeof rootId==='string','invalid source');
  const id=crypto.randomUUID(),event={event_uuid:id,guids:[],type:'artifact.build',priority:0,ttl_ms:null,payload:{rootId,sourceDigest,profile:'atlas-markdoc/1',builder:trusted.builderSourceDigest},created_at:Date.now(),max_age_days:null};
  await transact(this.#db,['roots','jobs',...inboxStores],'readwrite',async tx=>{
   const root=await request(tx.objectStore('roots').get(rootId));check(root?.sourceSha256===sourceDigest,'source root missing or changed');
   const jobs=tx.objectStore('jobs');check(await request(jobs.count())<16,'job retention limit reached');
   await receiveInTransaction(tx,event);
   jobs.add({id,event,phase:'waiting',attempts:0},id);
  });return id;
 }
 async list(){return transact(this.#db,['jobs'],'readonly',async tx=>{const s=tx.objectStore('jobs'),keys=await request(s.getAllKeys(undefined,17));check(keys.length<=16,'job limit exceeded');const rows=[];for(const id of keys){const j=await request(s.get(id));rows.push({id,phase:j.phase,sourceDigest:j.event.payload.sourceDigest,attempts:j.attempts});}return rows;});}
 async run(id){
  check(globalThis.navigator?.locks,'cross-tab execution fence unavailable');
  return navigator.locks.request(this.#name+':job:'+id,{ifAvailable:true},async lock=>{
   check(lock,'job already executing in another tab');
   const j=await transact(this.#db,['jobs',...inboxStores],'readwrite',async tx=>{
    const s=tx.objectStore('jobs'),job=await request(s.get(id));check(job,'unknown job');
    if(job.phase==='completed')return job;
    check(job.event.payload.builder===trusted.builderSourceDigest,'installed builder changed; original builder required');
    check(['waiting','running','failed'].includes(job.phase)&&job.attempts<16,'job state or retry limit');
    await recordInTransaction(tx,id,{status:'accepted_by',plugin_id:plugin});
    await recordInTransaction(tx,id,{status:'processing_by',plugin_id:plugin});
    job.phase='running';job.attempts++;s.put(job,id);return job;
   });
   if(j.phase==='completed')return this.#verify(j);
   try{
    const source=await PersistentSource.open(this.#name);let saved;try{saved=await source.restore(j.event.payload.rootId);}finally{source.close();}
    check(saved&&saved.sourceDigest===j.event.payload.sourceDigest,'source root failed verification');
    const result=await buildAtlas(saved.vfs,saved.sourceDigest);
    check(result.zip.length<=DEFAULT_POLICY.archive,'job output exceeds policy');
    const response=crypto.randomUUID(),output={zip:result.zip,statement:result.statement,response};
    await this.#verify({...j,output});
    await transact(this.#db,['jobs',...inboxStores],'readwrite',async tx=>{
     const s=tx.objectStore('jobs'),current=await request(s.get(id));check(current?.phase==='running'&&current.attempts===j.attempts,'job changed before commit');
     await recordInTransaction(tx,id,{status:'completed_with',plugin_id:plugin,response_uuid:response});
     s.put({...current,phase:'completed',output},id);
    });return result;
   }catch(error){
    await transact(this.#db,['jobs',...inboxStores],'readwrite',async tx=>{
     const s=tx.objectStore('jobs'),current=await request(s.get(id));if(current?.phase!=='running'||current.attempts!==j.attempts)return;
     // Keep sensitive paths or manuscript details out of persistent events.
     await recordInTransaction(tx,id,{status:'failed_by',plugin_id:plugin,error:'local build failed'});
     s.put({...current,phase:'failed'},id);
    });throw error;
   }
  });
 }
 async #verify(j){
  const {zip,statement}=j.output;
  check(zip instanceof Uint8Array&&zip.length<=DEFAULT_POLICY.archive&&statement?.subject?.length===1&&statement.subject[0].digest.sha256===await sha256(zip),'stored output digest mismatch');
  const vfs=await readZip(zip),files=new Map();for(const f of vfs.list())files.set(f.path,await vfs.read(f.path));
  const evidence=['META-INF/package.json','META-INF/sbom.cdx.json','META-INF/provenance.intoto.json'];
  for(const [i,key] of ['manifest_sha256','sbom_sha256','provenance_sha256'].entries())check(await sha256(files.get(evidence[i]))===statement.predicate[key],'stored evidence digest mismatch');
  const manifest=JSON.parse(text(files.get(evidence[0]))),provenance=JSON.parse(text(files.get(evidence[2])));
  check(manifest.schema==='ragbaz.artifact-package/1'&&Array.isArray(manifest.payload)&&files.size===manifest.payload.length+3,'invalid output inventory');
  const names=new Set(evidence);for(const p of manifest.payload){const b=files.get(p.name);check(!names.has(p.name)&&b&&b.length===p.size&&p.digest==='sha256:'+await sha256(b),'stored payload mismatch');names.add(p.name);}
  check(provenance.subject?.[0]?.digest?.sha256===statement.predicate.manifest_sha256&&provenance.predicate.sbom.sha256===statement.predicate.sbom_sha256,'provenance links mismatch');
  check(provenance.predicate.build.builder_source_sha256===j.event.payload.builder&&provenance.predicate.build.source_archive_sha256===j.event.payload.sourceDigest&&statement.predicate.source_archive_sha256===j.event.payload.sourceDigest,'job identity mismatch');
  return {zip,statement,files};
 }
 async eraseAll(){
  // Retained source roots are unchanged. Existing running workers cannot
  // publish after deletion because their final transaction checks job identity.
  await transact(this.#db,['jobs',...inboxStores],'readwrite',async tx=>{for(const name of ['jobs','events','changes'])tx.objectStore(name).clear();});
 }
}
