import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash,webcrypto} from 'node:crypto';
import {buildOciLayout} from '../src/oci-layout.js';
import {inspectOciFiles} from './fixtures/ragbaz-common/src/content/oci-layout-browser.js';
globalThis.crypto ??= webcrypto;
test('producer and pinned common inspector agree with independently calculated known bytes',async()=>{
  const vector=JSON.parse(await readFile(new URL('./fixtures/oci-layout.v1.json',import.meta.url),'utf8'));
  const encode=s=>new TextEncoder().encode(s);
  const layout=await buildOciLayout(Object.fromEntries(Object.entries(vector.inputs).map(([k,v])=>[k,encode(v)])));
  assert.deepEqual(layout.primary,vector.primary);
  assert.deepEqual(layout.referrers,vector.referrers);
  assert.deepEqual([...layout.files.keys()].sort(),Object.keys(vector.files).sort());
  for(const [path,bytes] of layout.files){
    assert.deepEqual(bytes,encode(vector.files[path]));
    if(path.startsWith('blobs/sha256/'))assert.equal(createHash('sha256').update(bytes).digest('hex'),path.split('/').at(-1));
  }
  const files=[...layout.files].map(([path,bytes])=>({name:path.split('/').at(-1),webkitRelativePath:'layout/'+path,size:bytes.length,arrayBuffer:async()=>Uint8Array.from(bytes).buffer}));
  const report=await inspectOciFiles(files);
  assert.equal(report.artifacts.length,3);
  assert.deepEqual(report.artifacts.find(x=>x.digest===vector.primary.digest).referrers,vector.referrers.map(x=>x.digest).sort());
});
