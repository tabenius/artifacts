// Scoped implementation of the read-session/staging semantics in
// ragbaz:substrate@0.1.0; asynchronous JS host binding, not a component ABI.
import {check,sha256,concat,safePath,chunkKey,recipeId} from './vfs.js';
const exact=(n)=>typeof n==='bigint'&&n>=0n&&n<=BigInt(Number.MAX_SAFE_INTEGER);
export function createScopedContent(vfs,{readCredit=1024*1024,stageBudget=16*1024*1024}={}){
 check(Number.isSafeInteger(readCredit)&&readCredit>0&&Number.isSafeInteger(stageBudget)&&stageBudget>0,'invalid host policy');
 const policy=Object.freeze({preferredReadBytes:BigInt(readCredit),maximumCallBytes:BigInt(Math.max(readCredit,stageBudget)),maximumOperationBytes:BigInt(stageBudget),deadlineMs:undefined});
 const staged=new Map(),recipes=new Map();let retained=0,reserved=0;
 const byId=id=>{const recipe=recipes.get(id)??vfs.list().find(x=>x.recipe_id===id)?.recipe;check(recipe,'recipe not in selected capability');return structuredClone(recipe);};
 async function readChunk(ref){const key=chunkKey(ref);check(ref.domain===vfs.domain,'chunk outside selected domain');const b=staged.get(key)??await vfs.readChunk(ref);check(b&&b.length===ref.size&&await sha256(b)===ref.sha256,'missing or invalid chunk');return b.slice();}
 async function readRecipe(recipe){const chunks=[];for(const c of recipe.chunks)chunks.push(await readChunk(c));const bytes=concat(chunks);check(bytes.length===recipe.size&&await sha256(bytes)===recipe.sha256,'recipe integrity failure');return bytes;}
 async function session(full,{offset,length}){
  check(exact(offset)&&exact(length)&&offset+length<=BigInt(full.length),'invalid range');
  const data=full.slice(Number(offset),Number(offset+length));
  const digest=await sha256(data);let at=0,terminal=false;
  return {policy:()=>({...policy}),progress:()=>BigInt(at),
   read(credit){check(!terminal&&exact(credit)&&credit>0n,'invalid read session or credit');
    if(at===data.length){terminal=true;return {tag:'end',val:{offset,length,sha256:digest}};}
    const size=Math.min(Number(credit),readCredit,data.length-at);const bytes=data.slice(at,at+size);at+=size;return {tag:'data',val:bytes};},
   cancel(){terminal=true;at=0;data.fill(0);}
  };
 }
 async function openBlob(id,range){return session(await readRecipe(byId(id)),range);}
 async function openChunk(ref,range){return session(await readChunk(ref),range);}
 function stage(path,{sha256:expected,size}){
  safePath(path);check(typeof expected==='string'&&/^[a-f0-9]{64}$/.test(expected)&&exact(size)&&size<=BigInt(stageBudget),'invalid staged blob');
  let parts=[],at=0,active=true;
  return {policy:()=>({...policy}),progress:()=>BigInt(at),
   append(bytes){check(active&&bytes instanceof Uint8Array&&bytes.length<=Number(size)-at,'staging budget or state');const n=Math.min(bytes.length,readCredit);if(n){parts.push(bytes.slice(0,n));at+=n;}return BigInt(n);},
   async commit(){check(active,'staging already closed');active=false;const bytes=concat(parts);parts=[];check(BigInt(bytes.length)===size&&await sha256(bytes)===expected,'staged blob integrity failure');const r=await vfs.put(path,bytes);return {recipeId:r.recipe_id,reference:r.recipe,created:true,durablePublication:false};},
   abort(){active=false;for(const b of parts)b.fill(0);parts=[];at=0;}
  };
 }
 function stageChunk(expected){
  expected=structuredClone(expected);const key=chunkKey(expected);check(expected.domain===vfs.domain&&expected.size<=stageBudget-retained-reserved,'chunk outside domain or staging budget');
  let parts=[],at=0,active=true;reserved+=expected.size;
  const release=()=>{reserved-=expected.size;active=false;};
  return {policy:()=>({...policy}),progress:()=>BigInt(at),
   append(bytes){check(active&&bytes instanceof Uint8Array&&bytes.length<=expected.size-at,'staging budget or state');const n=Math.min(bytes.length,readCredit);if(n){parts.push(bytes.slice(0,n));at+=n;}return BigInt(n);},
   async commit(){check(active,'staging already closed');active=false;const bytes=concat(parts);parts=[];try{
    check(bytes.length===expected.size&&await sha256(bytes)===expected.sha256,'chunk integrity failure');
    const old=staged.get(key)??await vfs.readChunk(expected);
    if(old){check(old.length===expected.size&&await sha256(old)===expected.sha256,'existing chunk integrity failure');return {reference:expected,created:false};}
    // Recheck after await: parallel sessions can publish the same key.
    if(staged.has(key))return {reference:expected,created:false};
    staged.set(key,bytes);retained+=bytes.length;return {reference:expected,created:true};
   }finally{reserved-=expected.size;}},
   abort(){if(active){release();for(const b of parts)b.fill(0);parts=[];at=0;}}
  };
 }
 async function publishRecipe(recipe){recipe=structuredClone(recipe);check(recipe.domain===vfs.domain&&recipe.size<=stageBudget,'recipe outside selected domain or budget');const id=await recipeId(recipe);await readRecipe(recipe);recipes.set(id,recipe);return id;}
 // Reader and writer are separately selectable by the host. A recipe ID
 // alone does not grant access. No file path or store key in reader calls.
 return {reader:Object.freeze({domain:()=>vfs.domain,capabilities:()=>vfs.capabilities,loadRecipe:byId,verifyChunk:async ref=>{await readChunk(ref);},openBlob,openChunk,openPlacement:()=>{throw Error('physical placement unavailable in memory host');}}),writer:Object.freeze({domain:()=>vfs.domain,stage,stageChunk,publishRecipe,publishPack:()=>{throw Error('pack publication unavailable in memory host');}})};
}
