import test from 'node:test';
import assert from 'node:assert/strict';
import {VFS,utf8,sha256} from '../src/vfs.js';
import {createWitContentHost} from '../src/component-host.js';
const code=expected=>e=>e.payload?.code===expected;
test('WIT 0.2 shape, separate grants, typed errors, credit and exact byte conversion',async()=>{
 const vfs=new VFS({budget:128,chunkBytes:4}),file=await vfs.put('a',utf8('abcd'));
 const denied=createWitContentHost(vfs);assert.throws(denied.selectedReader,code('denied'));assert.throws(denied.selectedWriter,code('denied'));
 const host=createWitContentHost(vfs,{allowReader:true,allowWriter:true,readCredit:2,stageBudget:32});
 const reader=host.selectedReader(),writer=host.selectedWriter();
 assert.equal(reader.capabilities().maximumObjectBytes,32n);
 const recipe=reader.loadRecipe(file.recipe_id);assert.equal(recipe.size,4n);assert.equal(recipe.chunkBytes,4n);
 const read=await reader.openBlob(file.recipe_id,{offset:1n,length:3n});assert.deepEqual(read.read(9n).val,utf8('bc'));assert.deepEqual(read.read(9n).val,utf8('d'));assert.equal(read.read(1n).tag,'end');
 await assert.rejects(reader.openChunk({...recipe.chunks[0],size:4},{offset:0n,length:4n}),code('invalid-input'));
 assert.throws(()=>reader.openPlacement({}),code('unsupported'));
 const bytes=utf8('xy'),ref={domain:vfs.domain,sha256:await sha256(bytes),size:2n};
 const staging=writer.stageChunk(ref);assert.equal(staging.append(bytes),2n);assert.deepEqual(await staging.commit(),{reference:ref,created:true});
 const newRecipe={domain:vfs.domain,sha256:ref.sha256,size:2n,chunkBytes:2n,chunks:[ref]};const id=await writer.publishRecipe(newRecipe);assert.deepEqual(reader.loadRecipe(id),newRecipe);
});
