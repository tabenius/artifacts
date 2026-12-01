import {PersistentSource,openLocalDatabase,transact,request} from '../src/local-store.js';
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
 await rejects(()=>store.save(vfs,bytes,'f'.repeat(64)));
 check((await store.restore()).sourceDigest===digest,'invalid save changed root');
 const db=await openLocalDatabase(name);
 await rejects(()=>transact(db,['roots'],'readwrite',async tx=>{tx.objectStore('roots').clear();throw Error('rollback');}));
 check((await store.restore()).sourceDigest===digest,'rollback lost source');
 await transact(db,['chunks'],'readwrite',async tx=>{const s=tx.objectStore('chunks'),keys=await request(s.getAllKeys());s.put(utf8('wrong'),keys[0]);});
 await rejects(()=>store.restore());await store.clear();check(await store.restore()===null,'clear failed');db.close();store.close();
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
 return 'passed';
}
globalThis.probe=run;
