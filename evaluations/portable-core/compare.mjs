import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {VFS,recipeId,utf8} from '../../artifact-builder/src/vfs.js';
const module = await import(pathToFileURL(process.argv[2]).href);
const api=module.preservation??module['ragbaz:artifact-probe/preservation@0.2.0'];
assert.ok(api?.observeBlob);
const caps={atomicCreateIfAbsent:true,boundedRangeRead:true,durablePublication:false,resumable:false,maximumObjectBytes:18446744073709551615n,transactions:false,encryptedAtRest:false,independentRecovery:false};
assert.deepEqual(api.echoCapabilities(caps),caps);
assert.deepEqual(api.echoCapabilities({...caps,maximumObjectBytes:undefined}),{...caps,maximumObjectBytes:undefined});
const domain='0123456789abcdef0123456789abcdef';
const toWit=r=>({domain:r.domain,sha256:r.sha256,size:BigInt(r.size),chunkBytes:BigInt(r.chunk_bytes),chunks:r.chunks.map(c=>({...c,size:BigInt(c.size)}))});
for(const bytes of [utf8('hello'),new Uint8Array(),utf8('abcabcabc!'),Uint8Array.from({length:200017},(_,i)=>i%251)]){
 for(const chunkBytes of [5,17,65536]){
  // Keep the large fixture bounded; the semantic API itself has no fixed frame size.
  if(bytes.length>100000&&chunkBytes<65536)continue;
  const vfs=new VFS({domain,chunkBytes});
  const result=await vfs.put('data',bytes);
  const native=api.observeBlob(domain,BigInt(chunkBytes),bytes);
  assert.deepEqual(native.recipe,toWit(result.recipe));
  assert.equal(native.recipeId,result.recipe_id);
  assert.equal(api.recipeIdentity(native.recipe),result.recipe_id);
  assert.deepEqual(await vfs.read('data'),bytes);
 }
}
const vfs=new VFS({domain,chunkBytes:5});
const {recipe}=await vfs.put('empty',new Uint8Array());
const invalid={...recipe,sha256:'f'.repeat(64)};
await assert.rejects(recipeId(invalid));
assert.throws(()=>api.recipeIdentity(toWit(invalid)));
const extra={...recipe,extra:true};await assert.rejects(recipeId(extra));
assert.equal(api.catalogueAlias('latest'),true);
assert.equal(api.catalogueAlias('latest-1'),true);
assert.equal(api.catalogueAlias('latest-2'),true);
assert.equal(api.catalogueAlias('latest-3'),false);
assert.equal(api.catalogueAlias('0.1.0'),false);
console.log('Native RebSync CAS and unit catalogue semantics agree with browser JS via generated component ABI');
