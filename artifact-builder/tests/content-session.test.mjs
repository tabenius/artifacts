import test from 'node:test';
import assert from 'node:assert/strict';
import {VFS,utf8,sha256,recipeId} from '../src/vfs.js';
import {createScopedContent} from '../src/content-session.js';
test('scoped read credit, staged chunk commit, recipe identity, cancel and refusal',async()=>{
 const vfs=new VFS({chunkBytes:5});const input=utf8('hello world');
 const f=await vfs.put('a',input);
 const {reader,writer}=createScopedContent(vfs,{readCredit:3,stageBudget:1024});
 const session=await reader.openBlob(f.recipe_id,{offset:1n,length:8n});
 assert.equal(session.read(10n).val.length,3);assert.equal(session.read(1n).val.length,1);
 assert.equal(session.progress(),4n);assert.equal(session.read(100n).val.length,3);assert.equal(session.read(100n).val.length,1);
 const end=session.read(1n);assert.equal(end.tag,'end');assert.equal(end.val.sha256,await sha256(input.slice(1,9)));assert.throws(()=>session.read(1n));
 await assert.rejects(reader.openBlob(f.recipe_id,{offset:11n,length:1n}));
 const c=f.recipe.chunks[0],rs=await reader.openChunk(c,{offset:0n,length:5n});rs.cancel();assert.throws(()=>rs.read(1n));
 const bytes=utf8('abcde'),ref={domain:vfs.domain,sha256:await sha256(bytes),size:5};
 const session2=writer.stageChunk(ref);assert.equal(session2.append(bytes),3n);assert.equal(session2.append(bytes.slice(3)),2n);
 assert.equal((await session2.commit()).created,true);assert.throws(()=>session2.append(bytes));
 const dup=writer.stageChunk(ref);dup.append(bytes);dup.append(bytes.slice(3));assert.equal((await dup.commit()).created,false);
 const recipe={schema:'rbq.blob-recipe.v1',domain:vfs.domain,sha256:ref.sha256,size:5,chunk_bytes:5,chunks:[ref]};
 const id=await writer.publishRecipe(recipe);assert.equal(id,await recipeId(recipe));assert.deepEqual(reader.loadRecipe(id),recipe);
 await reader.verifyChunk(ref);assert.equal(reader.capabilities().durablePublication,false);
 const wrong=writer.stageChunk({...ref,sha256:'f'.repeat(64)});wrong.append(bytes);wrong.append(bytes.slice(3));await assert.rejects(wrong.commit());
 const abandoned=writer.stageChunk(ref);abandoned.abort();await assert.rejects(abandoned.commit());
 assert.throws(()=>writer.stageChunk({...ref,domain:'f'.repeat(32)}));
});
test('VFS snapshots reconstruct exactly and refuse corrupt chunks',async()=>{
 const vfs=new VFS({chunkBytes:3});await vfs.put('first',utf8('abcabc'));await vfs.put('second',utf8('abc'));
 const snapshot=vfs.snapshot(),restored=await VFS.restore(snapshot);assert.deepEqual(restored.list(),vfs.list());assert.equal(restored.storedBytes,3);
 snapshot.chunks[0].bytes[0]^=1;await assert.rejects(VFS.restore(snapshot));
});

test('aggregate read budget is reserved before allocating and released on cancel/end',async()=>{
 const vfs=new VFS({chunkBytes:4,budget:64}); const file=await vfs.put('a',utf8('12345678'));
 const {reader}=createScopedContent(vfs,{stageBudget:8,readCredit:4});
 const first=await reader.openBlob(file.recipe_id,{offset:0n,length:1n});
 await assert.rejects(reader.openChunk(file.recipe.chunks[0],{offset:0n,length:1n}),/aggregate/);
 first.cancel();first.cancel();
 const second=await reader.openBlob(file.recipe_id,{offset:2n,length:0n});assert.equal(second.read(1n).tag,'end');
 const third=await reader.openChunk(file.recipe.chunks[0],{offset:0n,length:4n});assert.equal(third.read(4n).val.length,4);assert.equal(third.read(1n).tag,'end');
});
