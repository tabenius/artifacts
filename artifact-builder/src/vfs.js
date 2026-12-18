// Browser/Node/Deno/Bun portable, ephemeral, domain-scoped CAS.
import {declareCapabilities} from './capabilities.js';
const encoder=new TextEncoder();
export const sha256=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
export const utf8=s=>encoder.encode(s);
export const text=bytes=>new TextDecoder('utf-8',{fatal:true}).decode(bytes);
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s);
export function check(ok,msg){if(!ok)throw new Error(msg);}
function u64(n){const b=new Uint8Array(8);new DataView(b.buffer).setBigUint64(0,BigInt(n));return b;}
export function concat(parts){const out=new Uint8Array(parts.reduce((n,b)=>n+b.length,0));let at=0;for(const b of parts){out.set(b,at);at+=b.length;}return out;}
export function safePath(path){
 check(typeof path==='string'&&path.length<=512&&path.split('/').every(p=>/^[A-Za-z0-9_.-]+$/.test(p)&&p!=='.'&&p!=='..'&&!p.endsWith('.')&&!/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(p)),'unsafe or unsupported portable path');
 return path;
}
const fields=(value,names)=>value!==null&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===names.length&&names.every(k=>Object.hasOwn(value,k));
export function chunkKey(c){check(fields(c,['domain','sha256','size'])&&hex(c.domain,32)&&hex(c.sha256,64)&&Number.isSafeInteger(c.size)&&c.size>0&&c.size<=67108864,'invalid chunk');return 'cas/v1/domains/'+c.domain+'/chunks/sha256/'+c.sha256.slice(0,2)+'/'+c.sha256;}
export async function recipeId(r){
 check(fields(r,['schema','domain','sha256','size','chunk_bytes','chunks'])&&r.schema==='rbq.blob-recipe.v1'&&hex(r.domain,32)&&hex(r.sha256,64)&&Number.isSafeInteger(r.size)&&r.size>=0&&r.size<=17592186044416&&Number.isInteger(r.chunk_bytes)&&r.chunk_bytes>=1&&r.chunk_bytes<=67108864&&Array.isArray(r.chunks)&&r.chunks.length<=262144,'invalid recipe');
 let size=0;for(const [i,c] of r.chunks.entries()){chunkKey(c);check(c.domain===r.domain&&c.size<=r.chunk_bytes&&(i===r.chunks.length-1||c.size===r.chunk_bytes),'invalid chunk sequence');size+=c.size;}
 check(size===r.size&&r.chunks.length===Math.ceil(size/r.chunk_bytes),'recipe length mismatch');
 if(r.size===0)check(r.sha256==='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855','incorrect empty blob digest');
 return sha256(concat([utf8('rbq.blob-recipe.v1\0fixed-v1\0'),utf8(r.domain),utf8(r.sha256),u64(r.size),u64(r.chunk_bytes),u64(r.chunks.length),...r.chunks.flatMap(c=>[utf8(c.sha256),u64(c.size)])]));
}
export class VFS {
 #writing=false;#chunks=new Map();#recipes=new Map();#paths=new Map();#used=0;#logical=0;#limit;#domain;#chunkBytes;
 constructor({domain=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join(''),budget=64*1024*1024,chunkBytes=1024*1024}={}){
  check(hex(domain,32)&&Number.isSafeInteger(budget)&&budget>0&&Number.isInteger(chunkBytes)&&chunkBytes>0&&chunkBytes<=67108864,'invalid VFS policy');this.#domain=domain;this.#limit=budget;this.#chunkBytes=chunkBytes;
 }
 get domain(){return this.#domain;}
 get capabilities(){return declareCapabilities({atomicCreateIfAbsent:true,boundedRangeRead:false,durablePublication:false,transactions:false,resumable:false,maximumObjectBytes:BigInt(Math.min(this.#limit,this.#chunkBytes*262144,17592186044416)),encryptedAtRest:false,independentRecovery:false,scope:'single in-memory VFS logical object; atomic serialized put, no multi-operation transaction',rangeMode:'none',recovery:'explicit-verified-snapshot'});}
 async readChunk(reference){const key=chunkKey(reference);check(reference.domain===this.#domain,'chunk outside selected domain');const b=this.#chunks.get(key);if(!b)return undefined;check(b.length===reference.size&&await sha256(b)===reference.sha256,'chunk integrity failure');return b.slice();}
 snapshot(){
  check(!this.#writing,'VFS write in progress');
  return {domain:this.#domain,chunkBytes:this.#chunkBytes,files:this.list(),chunks:[...this.#chunks].map(([key,bytes])=>({key,bytes:bytes.slice()}))};
 }
 static async restore(snapshot,{budget=64*1024*1024}={}){
  check(snapshot&&Array.isArray(snapshot.files)&&snapshot.files.length<=512&&Array.isArray(snapshot.chunks)&&snapshot.chunks.length<=262144,'invalid snapshot');
  const vfs=new VFS({domain:snapshot.domain,chunkBytes:snapshot.chunkBytes,budget});
  const chunks=new Map();let total=0;
  for(const item of snapshot.chunks){check(item&&typeof item.key==='string'&&item.bytes instanceof Uint8Array&&!chunks.has(item.key),'invalid snapshot chunk');total+=item.bytes.length;check(total<=budget,'snapshot exceeds budget');chunks.set(item.key,item.bytes);}
  for(const file of snapshot.files){
   const r=file.recipe;check(r.domain===vfs.domain&&r.chunk_bytes===snapshot.chunkBytes&&r.size<=budget-vfs.logicalBytes&&await recipeId(r)===file.recipe_id,'invalid snapshot recipe');
   const parts=[];for(const c of r.chunks){const b=chunks.get(chunkKey(c));check(b&&b.length===c.size&&await sha256(b)===c.sha256,'snapshot chunk integrity failure');parts.push(b);}
   const bytes=concat(parts);check(await sha256(bytes)===r.sha256,'snapshot blob integrity failure');
   const restored=await vfs.put(file.path,bytes);check(restored.recipe_id===file.recipe_id,'snapshot reconstruction mismatch');
  }
  check(vfs.storedBytes===total&&vfs.snapshot().chunks.length===chunks.size,'unexpected unreferenced snapshot bytes');
  return vfs;
 }
 get storedBytes(){return this.#used;}
 get logicalBytes(){return this.#logical;}
 // All writes serialized by the caller. Concurrent calls are not supported.
 async put(path,input){
  check(!this.#writing,'concurrent VFS write refused');this.#writing=true;try{
  safePath(path);check(input instanceof Uint8Array&&input.length<=this.#limit-this.#logical,'logical budget exceeded');
  for(const p of this.#paths.keys()){const a=p.toLowerCase(),b=path.toLowerCase();check(a!==b&&!a.startsWith(b+'/')&&!b.startsWith(a+'/'),'duplicate or conflicting path');}
  const bytes=input.slice();const pending=new Map(),chunks=[];let extra=0;
  for(let at=0;at<bytes.length;at+=this.#chunkBytes){const b=bytes.slice(at,at+this.#chunkBytes);const c={domain:this.#domain,sha256:await sha256(b),size:b.length};const key=chunkKey(c);if(!this.#chunks.has(key)&&!pending.has(key)){pending.set(key,b);extra+=b.length;}chunks.push(c);}
  check(extra<=this.#limit-this.#used,'physical budget exceeded');
  const recipe={schema:'rbq.blob-recipe.v1',domain:this.#domain,sha256:await sha256(bytes),size:bytes.length,chunk_bytes:this.#chunkBytes,chunks};
  const id=await recipeId(recipe);for(const [k,b] of pending)this.#chunks.set(k,b);this.#used+=extra;this.#logical+=bytes.length;this.#recipes.set(id,recipe);this.#paths.set(path,id);return {path,recipe_id:id,recipe:structuredClone(recipe)};
  }finally{this.#writing=false;}
 }
 list(){return [...this.#paths].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([path,id])=>({path,recipe_id:id,recipe:structuredClone(this.#recipes.get(id))}));}
 async read(path){const r=this.#recipes.get(this.#paths.get(safePath(path)));check(r,'missing VFS path');const parts=[];for(const c of r.chunks){const b=this.#chunks.get(chunkKey(c));check(b&&b.length===c.size&&await sha256(b)===c.sha256,'chunk integrity failure');parts.push(b);}const result=concat(parts);check(result.length===r.size&&await sha256(result)===r.sha256,'blob integrity failure');return result;}
}
export async function ingestBlob(blob,budget){check(blob instanceof Blob&&blob.size<=budget,'blob budget exceeded');return new Uint8Array(await blob.arrayBuffer());}
export async function ingestURL(value,budget,signal){
 const url=new URL(value);check(url.protocol==='https:'&&!url.username&&!url.password,'HTTPS URL without credentials required');
 const res=await fetch(url,{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',cache:'no-store',signal});check(res.ok&&res.body,'URL retrieval failed');
 const reader=res.body.getReader(),parts=[];let n=0;try{for(;;){const {value,done}=await reader.read();if(done)break;n+=value.length;check(n<=budget,'URL budget exceeded');parts.push(value);}return concat(parts);}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}
}
export function ingestDOM(element,budget){
 check(element?.tagName==='SCRIPT'&&element.type==='application/octet-stream','expected inert DOM blob');
 const b64=element.textContent.trim();check(b64.length<=Math.ceil(budget/3)*4&&/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(b64),'invalid or oversized base64');
 const raw=atob(b64);check(raw.length<=budget,'DOM budget exceeded');return Uint8Array.from(raw,c=>c.charCodeAt(0));
}
