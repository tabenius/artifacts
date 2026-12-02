import {PersistentSource,openLocalDatabase,transact,request} from '../src/local-store.js';
import {BuildJobs} from '../src/build-jobs.js';
import {BrowserInbox} from '../src/browser-inbox.js';
import {readZip,writeZip} from '../src/zip.js';
import {sha256,utf8,text} from '../src/vfs.js';
import fixture from '../contracts/vendor/unit/inbox.v1.fixture.json';
const check=(x,m)=>{if(!x)throw Error(m);};
async function rejects(f){try{await f();}catch{return;}throw Error('expected refusal');}
export async function run(){
 const name='test-'+crypto.randomUUID();
 const bytes=await writeZip(new Map([['a',utf8('hello')],['b',utf8('hello')]]));
 const digest=await sha256(bytes),vfs=await readZip(bytes);
 let store=await PersistentSource.open(name);
 await store.save(vfs,bytes,digest);store.close();
 store=await PersistentSource.open(name);
 const r=await store.restore();check(r.sourceDigest===digest&&r.vfs.storedBytes===5&&text(await r.vfs.read('b'))==='hello','recovery failed');
 const secondBytes=await writeZip(new Map([['a',utf8('hello')],['c',utf8('world')]]));
 const secondDigest=await sha256(secondBytes),secondVfs=await readZip(secondBytes,undefined,{domain:vfs.domain});
 const second=await store.save(secondVfs,secondBytes,secondDigest);
 check((await store.list()).length===2,'second root lost first');
 check((await store.restore(r.rootId)).sourceDigest===digest,'first root lost');
 check((await store.restore()).sourceDigest===secondDigest,'selection not updated');
 await rejects(()=>store.save(vfs,bytes,'f'.repeat(64)));
 check((await store.restore()).sourceDigest===secondDigest,'invalid save changed root');
 const db=await openLocalDatabase(name);
 await rejects(()=>transact(db,['roots'],'readwrite',async tx=>{tx.objectStore('roots').clear();throw Error('rollback');}));
 check((await store.restore()).sourceDigest===secondDigest,'rollback lost source');
 await transact(db,['chunks'],'readwrite',async tx=>{const s=tx.objectStore('chunks'),keys=await request(s.getAllKeys());s.put(utf8('wrong'),keys.find(k=>k.endsWith('2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824')));});
 await rejects(()=>store.restore(r.rootId));await store.clear();check(await store.restore()===null,'clear failed');db.close();store.close();
 const inboxName=name+'-inbox';let i=await BrowserInbox.open(inboxName),other=await BrowserInbox.open(inboxName);
 const accepted=await Promise.all([i.receive(fixture.event),other.receive(fixture.event)]);check(accepted.filter(Boolean).length===1,'concurrent receipt not atomic');
 await rejects(()=>i.receive({...fixture.event,payload:fixture.conflict_payload}));
 for(const state of fixture.states){check(await i.record(fixture.event.event_uuid,state),'missing state');check(!await other.record(fixture.event.event_uuid,state),'duplicate state');}
 await rejects(()=>i.record('00000000-0000-4000-8000-000000000002',{status:'posted'}));
 i.close();other.close();i=await BrowserInbox.open(inboxName);
 const pending=await i.pending(100);check(pending.length===fixture.expected_pending_before_ack&&pending[0].state.status==='waiting','pending replay failed');
 check((await i.replay('',100)).length===1,'event replay failed');await i.acknowledge(pending[0].sequence);i.close();i=await BrowserInbox.open(inboxName);
 check((await i.pending(100)).length===fixture.expected_pending_after_ack,'ack not persisted');
 await rejects(()=>i.receive({...fixture.event,created_at:9007199254740992}));i.close();
 // Create a genuine version-1 database and ensure the additive upgrade
 // preserves the old selected-source record and its byte identities.
 const legacyName=name+'-legacy',req=indexedDB.open(legacyName,1);
 req.onupgradeneeded=()=>{for(const n of ['chunks','recipes','roots','archives','events','changes','sequence'])req.result.createObjectStore(n);};
 const legacy=await request(req),snap=vfs.snapshot();
 await transact(legacy,['chunks','recipes','roots','archives'],'readwrite',async tx=>{
  for(const c of snap.chunks)tx.objectStore('chunks').add(c.bytes,c.key);
  for(const f of snap.files)tx.objectStore('recipes').put(f.recipe,f.recipe_id);
  tx.objectStore('archives').add(bytes,'selected-source');
  tx.objectStore('roots').add({schema:'ragbaz.local-source-root/1',domain:snap.domain,chunkBytes:snap.chunkBytes,sourceSha256:digest,files:snap.files.map(f=>({path:f.path,recipe_id:f.recipe_id}))},'selected-source');
 });legacy.close();
 const migrated=await PersistentSource.open(legacyName);
 check((await migrated.restore()).sourceDigest===digest,'v1 root not recovered after upgrade');
 await migrated.save(secondVfs,secondBytes,secondDigest);check((await migrated.list()).length===2,'legacy root dropped');await migrated.clear();migrated.close();
 const jobName=name+'-jobs',sources=await PersistentSource.open(jobName),jobs=await BuildJobs.open(jobName);
 const source=await sources.save(vfs,bytes,digest);
 const job=await jobs.enqueue(source.rootId,digest);
 await rejects(()=>sources.clear());
 await navigator.locks.request(jobName+':job:'+job,async()=>{await rejects(()=>jobs.run(job));});
 check((await jobs.list())[0].phase==='waiting','lock contention changed state');
 const jd=await openLocalDatabase(jobName);await transact(jd,['jobs'],'readwrite',async tx=>{const s=tx.objectStore('jobs'),j=await request(s.get(job));s.put({...j,phase:'running',attempts:1},job);});jd.close();
 // Failed validation is a real state, never a successful completion.
 await rejects(()=>jobs.run(job));check((await jobs.list())[0].phase==='failed'&&(await jobs.list())[0].attempts===2,'interrupted job not retried or failure not recorded');
 const ji=await BrowserInbox.open(jobName);check((await ji.pending()).some(x=>x.state.status==='failed_by'),'missing failure observation');ji.close();
 await jobs.eraseAll();await sources.clear();jobs.close();sources.close();
 return 'passed';
}
globalThis.probe=run;
