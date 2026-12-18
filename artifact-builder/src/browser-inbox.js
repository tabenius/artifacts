import {browserInboxCapabilities} from './capabilities.js';
// Async IndexedDB adapter of unit-core's TransactionalInbox. The
// supported input is a validated JS object in the safe-integer JSON profile,
// not arbitrary JSON text. A transport parser must reject precision loss
// before handing a value to this adapter.
import {check,utf8} from './vfs.js';
import {openLocalDatabase,transact,request} from './local-store.js';
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const fields=(v,ks)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===ks.length&&ks.every(k=>Object.hasOwn(v,k));
function normalize(value,depth=0){
 check(depth<=32,'event nesting exceeds policy');
 if(value===null||typeof value==='boolean'||typeof value==='string')return value;
 if(typeof value==='number'){check(Number.isSafeInteger(value),'outside exact integer JSON profile');return value===0?0:value;}
 check(typeof value==='object'&&value!==null,'non-JSON value');
 if(Array.isArray(value))return value.map(v=>normalize(v,depth+1));
 check(Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null,'non-JSON object');
 return Object.fromEntries(Object.keys(value).sort().map(k=>[k,normalize(value[k],depth+1)]));
}
function canonical(value){const s=JSON.stringify(normalize(value));check(utf8(s).length<=256*1024,'event exceeds policy');return s;}
function eventBody(e){
 check(fields(e,['event_uuid','guids','type','priority','ttl_ms','payload','created_at','max_age_days'])&&uuid.test(e.event_uuid)&&Array.isArray(e.guids)&&e.guids.every(x=>typeof x==='string')&&typeof e.type==='string','invalid event');
 check(Number.isInteger(e.priority)&&e.priority>=-2147483648&&e.priority<=2147483647&&Number.isSafeInteger(e.created_at),'invalid event integers');
 check(e.ttl_ms===null||Number.isSafeInteger(e.ttl_ms)&&e.ttl_ms>=0,'invalid TTL');
 check(e.max_age_days===null||Number.isInteger(e.max_age_days)&&e.max_age_days>=0&&e.max_age_days<=4294967295,'invalid max age');
 return canonical(e);
}
const variants={waiting:[],posted:[],accepted_by:['plugin_id'],processing_by:['plugin_id'],completed_with:['plugin_id','response_uuid'],failed_by:['plugin_id','error'],no_handler:[],ignored_by:['plugin_id'],expired:[],revoked:[]};
function stateBody(state){check(state&&Object.hasOwn(variants,state.status),'unknown event state');const keys=variants[state.status];check(fields(state,['status',...keys])&&keys.every(k=>typeof state[k]==='string'),'invalid state');return canonical(state);}
export const inboxStores=['events','changes','sequence'];
const stores=inboxStores;
const limit=n=>{check(Number.isInteger(n)&&n>=0&&n<=4294967295,'invalid limit');return Math.min(n,100);};
async function append(tx,id,body){
 const key='last',counter=tx.objectStore('sequence'),changes=tx.objectStore('changes');
 const previous=await request(counter.get(key))||0;check(Number.isSafeInteger(previous)&&previous>=0&&previous<Number.MAX_SAFE_INTEGER,'sequence exhausted');
 const sequence=previous+1;counter.put(sequence,key);changes.add({sequence,event_uuid:id,state:JSON.parse(body),body,acknowledged:false},sequence);
}
export class BrowserInbox{
 get capabilities(){return browserInboxCapabilities;}
 #db;
 constructor(db){this.#db=db;}
 static async open(name='ragbaz-builder-inbox-v1'){return new BrowserInbox(await openLocalDatabase(name));}
 close(){this.#db.close();}
 async receive(event){
  return transact(this.#db,stores,'readwrite',tx=>receiveInTransaction(tx,event));
 }
 async record(id,state){
  return transact(this.#db,stores,'readwrite',tx=>recordInTransaction(tx,id,state));
 }
 async replay(after='',n=100){
  const count=limit(n);check(typeof after==='string'&&(after===''||uuid.test(after)),'invalid replay cursor');if(!count)return [];
  return transact(this.#db,['events'],'readonly',async tx=>(await request(tx.objectStore('events').getAll(IDBKeyRange.lowerBound(after,true),count))).map(JSON.parse));
 }
 async pending(n=100){
  const count=limit(n);if(!count)return [];
  return transact(this.#db,['changes'],'readonly',tx=>new Promise((resolve,reject)=>{const out=[],r=tx.objectStore('changes').openCursor();r.onerror=()=>reject(r.error);r.onsuccess=()=>{const c=r.result;if(!c||out.length===count)return resolve(out);if(!c.value.acknowledged){const {sequence,event_uuid,state}=c.value;out.push({sequence,event_uuid,state});}c.continue();};}));
 }
 async acknowledge(sequence){
  check(Number.isSafeInteger(sequence)&&sequence>0,'invalid acknowledgement');
  await transact(this.#db,['changes'],'readwrite',async tx=>{const s=tx.objectStore('changes'),c=await request(s.get(sequence));if(c&&!c.acknowledged)s.put({...c,acknowledged:true},sequence);});
 }
}

export async function receiveInTransaction(tx,event){
 const body=eventBody(event),id=event.event_uuid;
 const events=tx.objectStore('events'),old=await request(events.get(id));
 if(old!==undefined){check(old===body,'event UUID reused with different content');return false;}
 events.add(body,id);await append(tx,id,stateBody({status:'waiting'}));return true;
}
export async function recordInTransaction(tx,id,state){
 const body=stateBody(state);check(typeof id==='string'&&uuid.test(id),'invalid UUID');
 check(await request(tx.objectStore('events').get(id))!==undefined,'unknown event');
 const exists=await new Promise((resolve,reject)=>{const r=tx.objectStore('changes').openCursor();r.onerror=()=>reject(r.error);r.onsuccess=()=>{const c=r.result;if(!c)return resolve(false);if(c.value.event_uuid===id&&c.value.body===body)return resolve(true);c.continue();};});
 if(exists)return false;await append(tx,id,body);return true;
}
