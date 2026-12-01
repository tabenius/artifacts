// Trusted verification program; reads ZIP data only and executes no package code.
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {readZip} from '../src/zip.js';
import {sha256,text} from '../src/vfs.js';
const meta=['META-INF/package.json','META-INF/sbom.cdx.json','META-INF/provenance.intoto.json'];
export async function verifyPackage(bytes,detached){
 const vfs=await readZip(bytes),read=p=>vfs.read(p),object=async p=>JSON.parse(text(await read(p)));
 assert.equal(detached._type,'https://in-toto.io/Statement/v1');assert.equal(detached.subject.length,1);
 assert.equal(detached.subject[0].digest.sha256,await sha256(bytes));
 const [manifest,sbom,provenance]=await Promise.all(meta.map(object));
 for(const [name,key] of meta.map((n,i)=>[n,['manifest_sha256','sbom_sha256','provenance_sha256'][i]]))assert.equal(await sha256(await read(name)),detached.predicate[key]);
 assert.equal(manifest.schema,'ragbaz.artifact-package/1');assert.equal(manifest.entrypoint,'index.html');
 assert.deepEqual(vfs.list().map(x=>x.path).sort(),[...manifest.payload.map(p=>p.name),...meta].sort());
 for(const p of manifest.payload){const data=await read(p.name);assert.equal(p.size,data.length);assert.equal(p.digest,'sha256:'+await sha256(data));}
 assert.equal(provenance._type,'https://in-toto.io/Statement/v1');assert.equal(provenance.subject[0].digest.sha256,detached.predicate.manifest_sha256);
 assert.equal(provenance.predicate.sbom.sha256,detached.predicate.sbom_sha256);
 assert.equal(provenance.predicate.trust,'unsigned-self-observation');assert.equal(detached.predicate.trust,'unsigned-self-observation');
 assert.deepEqual(provenance.predicate.outputs,manifest.payload);
 assert.equal(sbom.bomFormat,'CycloneDX');assert.equal(sbom.specVersion,'1.6');
 const fileComponents=sbom.components.filter(c=>c.type==='file');
 assert.equal(fileComponents.length,manifest.payload.length);
 for(const p of manifest.payload){const cs=fileComponents.filter(c=>c.name===p.name);assert.equal(cs.length,1);assert.ok(cs[0].hashes.some(h=>h.alg==='SHA-256'&&h.content===p.digest.slice(7)));}
 return {archive_sha256:detached.subject[0].digest.sha256,manifest_sha256:detached.predicate.manifest_sha256,sbom_sha256:detached.predicate.sbom_sha256,provenance_sha256:detached.predicate.provenance_sha256,files:manifest.payload.length,trust:'integrity-checked; signer and origin not verified'};
}
const dir=process.env.ARTIFACT_OUTPUT;
if(dir&&process.argv[1]?.endsWith('/verify.mjs')){
 for(const name of ['builder','deliverable']){const bytes=new Uint8Array(await readFile(join(dir,name+'.zip')));const detached=JSON.parse(await readFile(join(dir,name+'.intoto.json'),'utf8'));console.log(JSON.stringify({artifact:name,...await verifyPackage(bytes,detached)}));}
}
