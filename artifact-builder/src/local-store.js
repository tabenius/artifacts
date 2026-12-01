import {check,sha256,VFS,recipeId} from './vfs.js';
import {readZip,DEFAULT_POLICY} from './zip.js';
export const request=r=>new Promise((resolve,reject)=>{r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});
export function done(tx){return new Promise((resolve,reject)=>{tx.oncomplete=resolve;tx.onabort=()=>reject(tx.error||Error('transaction aborted'));tx.onerror=()=>reject(tx.error||Error('transaction failed'));});}
export async function openLocalDatabase(name){
 check(typeof indexedDB!=='undefined','IndexedDB unavailable');
 const r=indexedDB.open(name,1);
 r.onupgradeneeded=()=>{const db=r.result;for(const store of ['chunks','recipes','roots','archives','events','changes','sequence'])db.createObjectStore(store);};
 const db=await request(r);db.onversionchange=()=>db.close();return db;
}
export async function transact(db,names,mode,fn){
 const tx=db.transaction(names,mode);const completion=done(tx);completion.catch(()=>{});
 try{const value=await fn(tx);await completion;return value;}catch(error){try{tx.abort();}catch{}await completion.catch(()=>{});throw error;}
}
const stores=['chunks','recipes','roots','archives'];
const ROOT='selected-source';
export class PersistentSource {
 #db;
 constructor(db){this.#db=db;}
 static async open(name='ragbaz-builder-source-v1'){return new PersistentSource(await openLocalDatabase(name));}
 get capabilities(){return {atomicRootCommit:true,sessionPersistence:true,durablePublication:false,encryptedAtRest:false,externalBackup:false};}
 close(){this.#db.close();}
 async save(vfs,archive,expected){
  check(archive instanceof Uint8Array&&archive.length<=DEFAULT_POLICY.archive&&await sha256(archive)===expected,'source archive digest mismatch');
  const snapshot=vfs.snapshot();
  // Check original bytes and the exact inventory before writing. This also
  // ensures callers cannot persist a VFS unrelated to the source archive.
  await this.#compare(snapshot,archive);
  await transact(this.#db,stores,'readwrite',async tx=>{
   for(const name of stores)tx.objectStore(name).clear();
   for(const c of snapshot.chunks)tx.objectStore('chunks').add(c.bytes,c.key);
   for(const f of snapshot.files)tx.objectStore('recipes').put(f.recipe,f.recipe_id);
   tx.objectStore('archives').add(archive.slice(),ROOT);
   tx.objectStore('roots').add({schema:'ragbaz.local-source-root/1',domain:snapshot.domain,chunkBytes:snapshot.chunkBytes,sourceSha256:expected,files:snapshot.files.map(f=>({path:f.path,recipe_id:f.recipe_id}))},ROOT);
  });
  return expected;
 }
 async #compare(snapshot,archive){
  const reparsed=await readZip(archive,DEFAULT_POLICY,{domain:snapshot.domain,chunkBytes:snapshot.chunkBytes});
  const a=snapshot.files.map(f=>[f.path,f.recipe_id]),b=reparsed.list().map(f=>[f.path,f.recipe_id]);
  check(JSON.stringify(a)===JSON.stringify(b),'source archive and recipe inventory differ');
 }
 async restore(){
  const data=await transact(this.#db,stores,'readonly',async tx=>{
   const root=await request(tx.objectStore('roots').get(ROOT));if(!root)return null;
   check(root.schema==='ragbaz.local-source-root/1'&&Array.isArray(root.files)&&root.files.length<=DEFAULT_POLICY.entries,'unsupported root');
   const archive=await request(tx.objectStore('archives').get(ROOT));check(archive instanceof Uint8Array&&archive.length<=DEFAULT_POLICY.archive,'missing source archive');
   const files=[];for(const f of root.files){const recipe=await request(tx.objectStore('recipes').get(f.recipe_id));check(recipe,'missing recipe');files.push({...f,recipe});}
   const keys=new Set();for(const f of files){check(Array.isArray(f.recipe.chunks)&&f.recipe.chunks.length<=262144,'invalid stored recipe');for(const c of f.recipe.chunks)keys.add('cas/v1/domains/'+c.domain+'/chunks/sha256/'+c.sha256.slice(0,2)+'/'+c.sha256);}
   check(keys.size<=262144,'too many chunks');const chunks=[];let total=0;
   for(const key of keys){const bytes=await request(tx.objectStore('chunks').get(key));check(bytes instanceof Uint8Array,'missing chunk');total+=bytes.length;check(total<=DEFAULT_POLICY.expanded,'stored chunks exceed budget');chunks.push({key,bytes});}
   return {root,archive,snapshot:{domain:root.domain,chunkBytes:root.chunkBytes,files,chunks}};
  });
  if(!data)return null;
  check(await sha256(data.archive)===data.root.sourceSha256,'persisted archive digest mismatch');
  const vfs=await VFS.restore(data.snapshot,{budget:DEFAULT_POLICY.expanded});
  await this.#compare(data.snapshot,data.archive);
  return {vfs,archive:data.archive,sourceDigest:data.root.sourceSha256};
 }
 async clear(){await transact(this.#db,stores,'readwrite',async tx=>{for(const name of stores)tx.objectStore(name).clear();});}
}
