// Trusted verification program; reads ZIP data only and executes no package code.
import {readFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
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
 assert.ok(['application/vnd.ragbaz.pwa.v1','application/vnd.ragbaz.builder.pwa.v1'].includes(manifest.artifactType));
 assert.ok(manifest.payload.some(p=>p.name===manifest.entrypoint),'entrypoint must be inventoried');
 assert.equal(new Set(manifest.payload.map(p=>p.name)).size,manifest.payload.length,'duplicate payload');
 assert.ok(manifest.payload.every(p=>!meta.includes(p.name)),'metadata cannot be payload');
 assert.equal(detached.predicateType,'https://ragbaz.cc/contracts/artifact-package-observation/v1');
 assert.deepEqual(vfs.list().map(x=>x.path).sort(),[...manifest.payload.map(p=>p.name),...meta].sort());
 for(const p of manifest.payload){const data=await read(p.name);assert.equal(p.size,data.length);assert.equal(p.digest,'sha256:'+await sha256(data));}
 assert.equal(provenance._type,'https://in-toto.io/Statement/v1');
 assert.equal(provenance.predicateType,'https://ragbaz.cc/contracts/artifact-build-observation/v1');
 assert.equal(provenance.predicate.schema,'ragbaz.artifact-build-observation/1');
 assert.equal(provenance.subject.length,1);
 assert.equal(provenance.subject[0].name,meta[0]);
 assert.equal(provenance.subject[0].digest.sha256,detached.predicate.manifest_sha256);
 const sourceDigest=manifest.artifactType==='application/vnd.ragbaz.builder.pwa.v1'
   ? provenance.predicate.builder_source_capsule_sha256 : provenance.predicate.build?.source_archive_sha256;
 assert.match(sourceDigest,/^[a-f0-9]{64}$/);
 assert.equal(sourceDigest,detached.predicate.source_archive_sha256,'source archive binding mismatch');
 assert.equal(provenance.predicate.sbom.sha256,detached.predicate.sbom_sha256);
 assert.equal(provenance.predicate.trust,'unsigned-self-observation');assert.equal(detached.predicate.trust,'unsigned-self-observation');
 assert.deepEqual(provenance.predicate.outputs,manifest.payload);
 assert.equal(sbom.bomFormat,'CycloneDX');assert.equal(sbom.specVersion,'1.6');
 const fileComponents=sbom.components.filter(c=>c.type==='file');
 assert.equal(fileComponents.length,manifest.payload.length);
 for(const p of manifest.payload){const cs=fileComponents.filter(c=>c.name===p.name);assert.equal(cs.length,1);assert.ok(cs[0].hashes.some(h=>h.alg==='SHA-256'&&h.content===p.digest.slice(7)));}
 return {archive_sha256:detached.subject[0].digest.sha256,manifest_sha256:detached.predicate.manifest_sha256,sbom_sha256:detached.predicate.sbom_sha256,provenance_sha256:detached.predicate.provenance_sha256,files:manifest.payload.length,trust:'integrity-checked; signer and origin not verified'};
}
export async function verifyReleaseSet(dir){
 const bytes=async name=>new Uint8Array(await readFile(join(dir,name)));
 const object=async name=>JSON.parse(text(await bytes(name)));
 const builderBytes=await bytes('builder.zip'),deliverableBytes=await bytes('deliverable.zip');
 const bs=await object('builder.intoto.json'),ds=await object('deliverable.intoto.json');
 const reports=[{artifact:'builder',...await verifyPackage(builderBytes,bs)},{artifact:'deliverable',...await verifyPackage(deliverableBytes,ds)}];
 const builder=await readZip(builderBytes),deliverable=await readZip(deliverableBytes);
 const bp=JSON.parse(text(await builder.read(meta[2]))).predicate,dp=JSON.parse(text(await deliverable.read(meta[2]))).predicate;
 const capsuleBytes=await bytes('builder-source-capsule.zip'),cs=await object('builder-source-capsule.intoto.json');
 const capsule=await readZip(capsuleBytes),manifest=JSON.parse(text(await capsule.read('builder-source-capsule.json')));
 const capsuleDigest=await sha256(capsuleBytes);
 assert.equal(cs.subject[0].digest.sha256,capsuleDigest);
 assert.equal(bs.predicate.source_archive_sha256,capsuleDigest);
 assert.equal(bp.builder_source_capsule_sha256,capsuleDigest);
 assert.deepEqual(manifest.inputs,bp.inputs);
 assert.equal(manifest.source_identity_sha256,await sha256(new TextEncoder().encode(JSON.stringify(manifest.inputs))));
 assert.equal(cs.predicate.builder_source_sha256,manifest.source_identity_sha256);
 assert.equal(bp.builder_source_sha256,manifest.source_identity_sha256);
 assert.deepEqual(capsule.list().map(x=>x.path).sort(),[...manifest.inputs.map(x=>x.path),'builder-source-capsule.json'].sort());
 for(const item of manifest.inputs){const b=await capsule.read(item.path);assert.equal(b.length,item.size);assert.equal(await sha256(b),item.sha256);}
 assert.equal(dp.build.builder_source_sha256,bp.builder_source_sha256);
 assert.equal(dp.build.installed_profile_sha256,bp.installed_profile_sha256);
 const atlasBytes=await bytes('atlas-source-capsule.zip'),as=await object('atlas-source-capsule.intoto.json'),atlasDigest=await sha256(atlasBytes),atlas=await readZip(atlasBytes);
 assert.equal(as.subject[0].digest.sha256,atlasDigest);assert.equal(bp.embedded_capsule_sha256,atlasDigest);
 assert.equal(ds.predicate.source_archive_sha256,atlasDigest);assert.equal(dp.build.source_archive_sha256,atlasDigest);
 assert.deepEqual(atlas.list().map(x=>x.path).sort(),as.predicate.files.map(x=>x.name).sort());
 for(const item of as.predicate.files){const b=await atlas.read(item.name);assert.equal(b.length,item.size);assert.equal('sha256:'+await sha256(b),item.digest);}
 assert.deepEqual(atlas.list().map(x=>x.path).sort(),dp.inputs.map(x=>x.path).sort());
 for(const item of dp.inputs){const b=await atlas.read(item.path);assert.equal(b.length,item.size);assert.equal(await sha256(b),item.sha256);}
 reports.push({artifact:'builder-source-capsule',archive_sha256:capsuleDigest,source_identity_sha256:manifest.source_identity_sha256,files:manifest.inputs.length});
 reports.push({artifact:'atlas-source-capsule',archive_sha256:atlasDigest,files:as.predicate.files.length});
 let cache;
 try{cache=await object('dependency-cache.json');}catch(error){if(error.code!=='ENOENT'||process.env.REQUIRE_DEPENDENCY_CACHE==='1')throw error;}
 if(cache){
  assert.equal(cache.schema,'ragbaz.dependency-cache-observation/1');assert.equal(cache.source_capsule_sha256,capsuleDigest);
  assert.equal(cache.archive.name,'dependency-cache.tar.gz');
  const path=join(dir,cache.archive.name);assert.equal((await stat(path)).size,cache.archive.size);
  const h=createHash('sha256');for await(const b of createReadStream(path))h.update(b);assert.equal(h.digest('hex'),cache.archive.sha256);
  assert.deepEqual(Object.keys(cache.locks).sort(),['artifact-builder/package-lock.json','preservation-atlas/source-capsule/package-lock.json']);
  for(const [name,digest] of Object.entries(cache.locks))assert.equal(await sha256(await capsule.read(name)),digest);
  reports.push({artifact:'dependency-cache',archive_sha256:cache.archive.sha256,host:cache.host,trust:'integrity checked; runtime and operating system excluded'});
 }
 return reports;
}
const dir=process.env.ARTIFACT_OUTPUT;
if(dir&&process.argv[1]?.endsWith('/verify.mjs'))for(const report of await verifyReleaseSet(dir))console.log(JSON.stringify(report));
