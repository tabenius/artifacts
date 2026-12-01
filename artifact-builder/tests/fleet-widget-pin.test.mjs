import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const directory=new URL("../../Forge/widgets/",import.meta.url);
test('fleet widget source matches exact common pin',async()=>{
 const pin=JSON.parse(await readFile(new URL('PIN.json',directory),'utf8'));
 assert.equal(pin.repository,'tabenius/ragbaz-common');
 assert.match(pin.commit,/^[a-f0-9]{40}$/);
 assert.deepEqual(Object.keys(pin.files).sort(),['LICENSE','fleet-file-picker.js','fleet-observations.js','fleet-widget.css','fleet-widget.js'].sort());
 for(const [name,sha] of Object.entries(pin.files)){
  const bytes=await readFile(new URL(name,directory));
  assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),sha,name);
 }
});
