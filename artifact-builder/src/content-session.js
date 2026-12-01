// Scoped implementation of the read-session/staging semantics in
// ragbaz:substrate@0.1.0; asynchronous JS host binding, not a component ABI.
import {check,sha256,concat,safePath} from './vfs.js';
const exact=(n)=>typeof n==='bigint'&&n>=0n&&n<=BigInt(Number.MAX_SAFE_INTEGER);
export function createScopedContent(vfs,{readCredit=1024*1024,stageBudget=16*1024*1024}={}){
 check(Number.isSafeInteger(readCredit)&&readCredit>0&&Number.isSafeInteger(stageBudget)&&stageBudget>0,'invalid host policy');
 const policy=Object.freeze({preferredReadBytes:BigInt(readCredit),maximumCallBytes:BigInt(Math.max(readCredit,stageBudget)),maximumOperationBytes:BigInt(stageBudget),deadlineMs:undefined});
 const byId=id=>{const f=vfs.list().find(x=>x.recipe_id===id);check(f,'recipe not in selected capability');return f;};
 async function openBlob(id,{offset,length}){
  const f=byId(id);check(exact(offset)&&exact(length)&&offset+length<=BigInt(f.recipe.size),'invalid range');
  const full=await vfs.read(f.path),data=full.slice(Number(offset),Number(offset+length));
  const digest=await sha256(data);let at=0,terminal=false;
  return {policy:()=>({...policy}),progress:()=>BigInt(at),
   read(credit){check(!terminal&&exact(credit)&&credit>0n,'invalid read session or credit');
    if(at===data.length){terminal=true;return {tag:'end',val:{offset,length,sha256:digest}};}
    const size=Math.min(Number(credit),readCredit,data.length-at);const bytes=data.slice(at,at+size);at+=size;return {tag:'data',val:bytes};},
   cancel(){terminal=true;at=0;data.fill(0);}
  };
 }
 function stage(path,{sha256:expected,size}){
  safePath(path);check(typeof expected==='string'&&/^[a-f0-9]{64}$/.test(expected)&&exact(size)&&size<=BigInt(stageBudget),'invalid staged blob');
  let parts=[],at=0,active=true;
  return {policy:()=>({...policy}),progress:()=>BigInt(at),
   append(bytes){check(active&&bytes instanceof Uint8Array&&bytes.length<=Number(size)-at,'staging budget or state');const n=Math.min(bytes.length,readCredit);if(n){parts.push(bytes.slice(0,n));at+=n;}return BigInt(n);},
   async commit(){check(active,'staging already closed');active=false;const bytes=concat(parts);parts=[];check(BigInt(bytes.length)===size&&await sha256(bytes)===expected,'staged blob integrity failure');const r=await vfs.put(path,bytes);return {recipeId:r.recipe_id,reference:r.recipe,created:true,durablePublication:false};},
   abort(){active=false;for(const b of parts)b.fill(0);parts=[];at=0;}
  };
 }
 // Reader and writer are separately selectable by the host. A recipe ID
 // alone does not grant access. No file path or store key in reader calls.
 return {reader:Object.freeze({domain:()=>vfs.domain,capabilities:()=>vfs.capabilities,loadRecipe:id=>byId(id).recipe,openBlob}),writer:Object.freeze({domain:()=>vfs.domain,stage})};
}
