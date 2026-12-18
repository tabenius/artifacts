// Explicit asynchronous resource adapter to the WIT 0.2 value shapes.
// No ambient authority; caller selects reader and writer independently.
// This is an adapter for an async-capable embedding, not a synchronous jco import.
import {createScopedContent} from './content-session.js';
import {chunkKey,recipeId} from './vfs.js';
class ServiceError extends Error {
 constructor(code,retryable=false){super(code);this.payload={code,retryable};}
}
const deny=()=>{throw new ServiceError('denied');};
const unsupported=()=>{throw new ServiceError('unsupported');};
const invalid=()=>{throw new ServiceError('invalid-input');};
function exact(n){if(typeof n!=='bigint'||n<0n||n>BigInt(Number.MAX_SAFE_INTEGER))invalid();return Number(n);}
function chunk(c){if(!c||typeof c!=='object')invalid();const native={domain:c.domain,sha256:c.sha256,size:exact(c.size)};try{chunkKey(native);}catch{invalid();}return native;}
function fromRecipe(r){if(!r||!Array.isArray(r.chunks)||r.chunks.length>262144)invalid();return {schema:'rbq.blob-recipe.v1',domain:r.domain,sha256:r.sha256,size:exact(r.size),chunk_bytes:exact(r.chunkBytes),chunks:r.chunks.map(chunk)};}
const toChunk=c=>({domain:c.domain,sha256:c.sha256,size:BigInt(c.size)});
const toRecipe=r=>({domain:r.domain,sha256:r.sha256,size:BigInt(r.size),chunkBytes:BigInt(r.chunk_bytes),chunks:r.chunks.map(toChunk)});
const caps=c=>({atomicCreateIfAbsent:c.atomicCreateIfAbsent,boundedRangeRead:c.boundedRangeRead,durablePublication:c.durablePublication,resumable:c.resumable,maximumObjectBytes:c.maximumObjectBytes??undefined,transactions:c.transactions,encryptedAtRest:c.encryptedAtRest,independentRecovery:c.independentRecovery});
function asError(error){
 if(error instanceof ServiceError)return error;
 // Conservative collapse of unknown errors; never transmit private exception strings.
 const msg=String(error?.message??'');
 if(/budget|limit|credit.*exceed/.test(msg))return new ServiceError('exhausted');
 if(/integrity|digest|mismatch/.test(msg))return new ServiceError('integrity-failed');
 if(/outside|selected domain/.test(msg))return new ServiceError('denied');
 if(/missing|not in selected/.test(msg))return new ServiceError('not-found');
 if(/invalid|closed|already|state|range|credit/.test(msg))return new ServiceError('invalid-input');
 return new ServiceError('unavailable',false);
}
const sync=fn=>(...args)=>{try{return fn(...args);}catch(e){throw asError(e);}};
const asyncCall=fn=>async(...args)=>{try{return await fn(...args);}catch(e){throw asError(e);}};
const range=r=>{if(!r)invalid();exact(r.offset);exact(r.length);return r;};
const readerSession=s=>Object.freeze({policy:s.policy,progress:s.progress,read:sync(s.read),cancel:s.cancel});
const staging=s=>Object.freeze({policy:s.policy,progress:s.progress,append:sync(s.append),commit:asyncCall(async()=>{const result=await s.commit();return {reference:toChunk(result.reference),created:result.created};}),abort:s.abort});
export function createWitContentHost(vfs,{allowReader=false,allowWriter=false,...policy}={}){
 const {reader,writer}=createScopedContent(vfs,policy);
 const read=Object.freeze({domain:reader.domain,capabilities:()=>caps(reader.capabilities()),loadRecipe:sync(id=>toRecipe(reader.loadRecipe(id))),verifyChunk:asyncCall(ref=>reader.verifyChunk(chunk(ref))),openChunk:asyncCall(async(ref,r)=>readerSession(await reader.openChunk(chunk(ref),range(r)))),openBlob:asyncCall(async(id,r)=>readerSession(await reader.openBlob(id,range(r)))),openPlacement:unsupported});
 const write=Object.freeze({domain:writer.domain,capabilities:()=>caps(writer.capabilities()),stageChunk:sync(ref=>staging(writer.stageChunk(chunk(ref)))),publishRecipe:asyncCall(async r=>{const native=fromRecipe(r);try{await recipeId(native);}catch{invalid();}return writer.publishRecipe(native);}),publishPack:unsupported});
 return Object.freeze({selectedReader:()=>allowReader?read:deny(),selectedWriter:()=>allowWriter?write:deny()});
}
