import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {projectCiSnapshot} from '../../Forge/widgets/fleet-v2/widgets/fleet-dashboard.js';
const directory=new URL('../../Forge/widgets/fleet-v2/',import.meta.url);
test('Forge v2 dashboard source matches exact pin',async()=>{
 const pin=JSON.parse(await readFile(new URL('PIN.json',directory),'utf8'));
 assert.equal(pin.repository,'tabenius/ragbaz-common');
 assert.match(pin.commit,/^[a-f0-9]{40}$/);
 assert.deepEqual(Object.keys(pin.files).sort(),['LICENSE','widgets/fleet-dashboard.js','widgets/substrate-report.js','widgets/fleet-dashboard-widget.js','widgets/fleet-observations.js','widgets/fleet-widget.css','content/oci-inspection.js','content/evidence-inspector.js'].sort());
 for(const [name,sha] of Object.entries(pin.files)){
  const bytes=await readFile(new URL(name,directory));
  assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),sha,name);
 }
 const at='2026-12-01T22:00:00Z',commit='a'.repeat(40);
 const obs={schema:'ragbaz.ci.run-observation/1',repository:{forge:'github',owner:'fixture',name:'repo'},workflow:'ci.yml',commit,observed_at:at,availability:'missing',reason:'no run'};
 const report=projectCiSnapshot({schema:'ragbaz.ci.snapshot/1',started_at:at,observed_at:at,pairs:[{repository:'fixture/repo',workflow:'ci.yml',commit,observations:[obs]}]},{now:Date.parse(at)});
 assert.equal(report.pairs[0].github.qualification,'missing');
});
