import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {VFS,recipeId,chunkKey,utf8,sha256,ingestDOM} from '../src/vfs.js';
import {readZip,writeZip} from '../src/zip.js';
import {buildAtlas} from '../src/build.js';
import {verifyPackage} from '../scripts/verify.mjs';
const vector=JSON.parse(await readFile(new URL('../contracts/vendor/rebsync/blob-recipe.v1.vectors.json',import.meta.url)));
test('RBQ canonical vectors, exact reconstruction and same-domain dedup',async()=>{
 assert.equal(await recipeId(vector.recipe),vector.recipe_id);
 const v=new VFS({domain:vector.recipe.domain,chunkBytes:5});
 const a=await v.put('a',utf8(vector.input_utf8));assert.deepEqual(a.recipe,vector.recipe);assert.equal(a.recipe_id,vector.recipe_id);
 await v.put('b',utf8('hello'));assert.equal(v.storedBytes,5);assert.equal(v.logicalBytes,10);assert.deepEqual(await v.read('a'),utf8('hello'));
 await assert.rejects(v.put('../bad',utf8('x')));await assert.rejects(v.put('A',utf8('x')));
});
test('ZIP bounds and deterministic packaging',async()=>{
 const files=new Map([['a',utf8('hello')],['b',utf8('world')]]);
 const a=await writeZip(files),b=await writeZip(files);assert.deepEqual(a,b);assert.deepEqual(await (await readZip(a)).read('b'),utf8('world'));
 await assert.rejects(readZip(a,{archive:100000,entry:4,expanded:100000,entries:100}));
 await assert.rejects(writeZip(new Map([['../escape',utf8('x')]])));
 assert.deepEqual(ingestDOM({tagName:'SCRIPT',type:'application/octet-stream',textContent:'aGVsbG8='},5),utf8('hello'));
});
test('installed profile builds and verifies; altered scripts refused; evidence tampering refused',async()=>{
 const dir=process.env.ARTIFACT_OUTPUT;assert.ok(dir,'ARTIFACT_OUTPUT required');
 const src=new Uint8Array(await readFile(join(dir,'atlas-source-capsule.zip')));
 const v=await readZip(src),r=await buildAtlas(v,await sha256(src));
 const report=await verifyPackage(r.zip,r.statement);assert.equal(report.files,12);
 await writeFile(join(dir,'deliverable.zip'),r.zip);await writeFile(join(dir,'deliverable.intoto.json'),JSON.stringify(r.statement,null,2)+'\n');
 const tampered=r.zip.slice();tampered[10]^=1;await assert.rejects(verifyPackage(tampered,r.statement));
 const altered=new Map();for(const f of v.list())altered.set(f.path,await v.read(f.path));altered.set('demo/preservation/atlas.js',utf8('throw Error("must never execute")'));
 await assert.rejects(buildAtlas(await readZip(await writeZip(altered)),await sha256(src)),/unsupported changed source/);
 const files=new Map(r.files);files.set('META-INF/sbom.cdx.json',utf8('{}'));const zip=await writeZip(files);const forged=structuredClone(r.statement);forged.subject[0].digest.sha256=await sha256(zip);await assert.rejects(verifyPackage(zip,forged));
 const builder=new Uint8Array(await readFile(join(dir,'builder.zip')));const statement=JSON.parse(await readFile(join(dir,'builder.intoto.json'),'utf8'));await verifyPackage(builder,statement);
 const builderVfs=await readZip(builder);const sbom=JSON.parse(new TextDecoder().decode(await builderVfs.read('META-INF/sbom.cdx.json')));assert.ok(sbom.components.some(c=>c.name==='@zip.js/zip.js'&&c.type==='library'));assert.ok(sbom.components.some(c=>c.name==='@markdoc/markdoc'&&c.type==='library'));
});
