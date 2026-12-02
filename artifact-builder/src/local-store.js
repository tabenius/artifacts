import {check,sha256,VFS,chunkKey} from './vfs.js';
import {readZip,DEFAULT_POLICY} from './zip.js';
export const request=r=>new Promise((resolve,reject)=>{r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});
export function done(tx){return new Promise((resolve,reject)=>{tx.oncomplete=resolve;tx.onabort=()=>reject(tx.error||Error('transaction aborted'));tx.onerror=()=>reject(tx.error||Error('transaction failed'));});}
export async function openLocalDatabase(name){
 check(typeof indexedDB!=='undefined','IndexedDB unavailable');
 const r=indexedDB.open(name,2);
 r.onupgradeneeded=()=>{const db=r.result;for(const store of ['chunks','recipes','roots','archives','events','changes','sequence','selection','jobs'])if(!db.objectStoreNames.contains(store))db.createObjectStore(store);};
 const db=await request(r);db.onversionchange=()=>db.close();return db;
}
export async function transact(db,names,mode,fn){
 const tx=db.transaction(names,mode);const completion=done(tx);completion.catch(()=>{});
 try{const value=await fn(tx);await completion;return value;}catch(error){try{tx.abort();}catch{}await completion.catch(()=>{});throw error;}
}
export const sourceStores=['chunks','recipes','roots','archives','selection'];
const stores=sourceStores;
const MAX_ROOTS=8;
const equal=(a,b)=>a instanceof Uint8Array&&b instanceof Uint8Array&&a.length===b.length&&a.every((v,i)=>v===b[i]);
async function immutable(store,key,value,compare){const old=await request(store.get(key));if(old===undefined)store.add(value,key);else check(compare(old,value),'immutable object conflict');}
const ROOT='selected-source';
export class PersistentSource {
 #db;
 constructor(db){this.#db=db;}
 static async open(name='ragbaz-builder-source-v1'){return new PersistentSource(await openLocalDatabase(name));}
 get capabilities(){return {atomicRootCommit:true,sessionPersistence:true,durablePublication:false,encryptedAtRest:false,externalBackup:false};}
 close(){this.#db.close();}
 async save(vfs,archive,expected){
  check(archive instanceof Uint8Array&&archive.length<=DEFAULT_POLICY.archive,'invalid source archive');archive=archive.slice();
  check(await sha256(archive)===expected,'source archive digest mismatch');
  const snapshot=vfs.snapshot();
  // Check original bytes and the exact inventory before writing. This also
  // ensures callers cannot persist a VFS unrelated to the source archive.
  await this.#compare(snapshot,archive);
  const id=await sha256(new TextEncoder().encode(JSON.stringify([snapshot.domain,snapshot.chunkBytes,expected])));
  const root={schema:'ragbaz.local-source-root/1',domain:snapshot.domain,chunkBytes:snapshot.chunkBytes,sourceSha256:expected,files:snapshot.files.map(f=>({path:f.path,recipe_id:f.recipe_id}))};
  await transact(this.#db,stores,'readwrite',async tx=>{
   const roots=tx.objectStore('roots');
   if(await request(roots.get(id))===undefined)check(await request(roots.count())<MAX_ROOTS,'local root limit reached; export and erase retained data first');
   for(const c of snapshot.chunks)await immutable(tx.objectStore('chunks'),c.key,c.bytes,equal);
   for(const f of snapshot.files)await immutable(tx.objectStore('recipes'),f.recipe_id,f.recipe,(a,b)=>JSON.stringify(a)===JSON.stringify(b));
   await immutable(tx.objectStore('archives'),id,archive.slice(),equal);
   await immutable(roots,id,root,(a,b)=>JSON.stringify(a)===JSON.stringify(b));
   tx.objectStore('selection').put(id,ROOT);
  });
  return {sourceDigest:expected,rootId:id};
 }
 async #compare(snapshot,archive){
  const reparsed=await readZip(archive,DEFAULT_POLICY,{domain:snapshot.domain,chunkBytes:snapshot.chunkBytes});
  const a=snapshot.files.map(f=>[f.path,f.recipe_id]),b=reparsed.list().map(f=>[f.path,f.recipe_id]);
  check(JSON.stringify(a)===JSON.stringify(b),'source archive and recipe inventory differ');
 }
 async list(){return transact(this.#db,['roots'],'readonly',async tx=>{const s=tx.objectStore('roots'),keys=await request(s.getAllKeys(undefined,MAX_ROOTS+1));check(keys.length<=MAX_ROOTS,'root limit exceeded');const out=[];for(const id of keys){const r=await request(s.get(id));out.push({id,sourceDigest:r.sourceSha256,domain:r.domain});}return out;});}
 async restore(id){
  const data=await transact(this.#db,stores,'readonly',async tx=>{
   const selected=id??await request(tx.objectStore('selection').get(ROOT))??ROOT;
   const root=await request(tx.objectStore('roots').get(selected));if(!root)return null;
   check(root.schema==='ragbaz.local-source-root/1'&&Array.isArray(root.files)&&root.files.length<=DEFAULT_POLICY.entries,'unsupported root');
   const archive=await request(tx.objectStore('archives').get(selected));check(archive instanceof Uint8Array&&archive.length<=DEFAULT_POLICY.archive,'missing source archive');
   const files=[];for(const f of root.files){const recipe=await request(tx.objectStore('recipes').get(f.recipe_id));check(recipe,'missing recipe');files.push({...f,recipe});}
   const keys=new Set();for(const f of files){check(Array.isArray(f.recipe.chunks)&&f.recipe.chunks.length<=262144,'invalid stored recipe');for(const c of f.recipe.chunks)keys.add(chunkKey(c));}
   check(keys.size<=262144,'too many chunks');const chunks=[];let total=0;
   for(const key of keys){const bytes=await request(tx.objectStore('chunks').get(key));check(bytes instanceof Uint8Array,'missing chunk');total+=bytes.length;check(total<=DEFAULT_POLICY.expanded,'stored chunks exceed budget');chunks.push({key,bytes});}
   return {root,archive,id:selected,snapshot:{domain:root.domain,chunkBytes:root.chunkBytes,files,chunks}};
  });
  if(!data)return null;
  check(await sha256(data.archive)===data.root.sourceSha256,'persisted archive digest mismatch');
  if(data.id!==ROOT)check(data.id===await sha256(new TextEncoder().encode(JSON.stringify([data.root.domain,data.root.chunkBytes,data.root.sourceSha256]))),'root identity mismatch');
  const vfs=await VFS.restore(data.snapshot,{budget:DEFAULT_POLICY.expanded});
  await this.#compare(data.snapshot,data.archive);
  return {vfs,archive:data.archive,sourceDigest:data.root.sourceSha256,rootId:data.id};
 }
 async clear(){await transact(this.#db,[...stores,'jobs'],'readwrite',async tx=>{check(await request(tx.objectStore('jobs').count())===0,'retained jobs pin source roots; erase jobs explicitly first');for(const name of stores)tx.objectStore(name).clear();});}
}
