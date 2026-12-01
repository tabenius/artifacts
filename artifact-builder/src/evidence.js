import {sha256,utf8,check} from './vfs.js';
export const json=x=>utf8(JSON.stringify(x,null,2)+'\n');
export async function descriptor(name,bytes,mediaType='application/octet-stream'){
 return {name,mediaType,digest:'sha256:'+await sha256(bytes),size:bytes.length};
}
export async function inventory(files){
 const out=[];for(const [name,bytes] of [...files].sort(([a],[b])=>a<b?-1:a>b?1:0))out.push(await descriptor(name,bytes));
 return out;
}
export async function packageEvidence(files,inputs,build){
 // The manifest covers payload only, never itself or its enclosing archive.
 const payload=await inventory(files);
 const manifest={schema:'ragbaz.artifact-package/1',artifactType:'application/vnd.ragbaz.pwa.v1',entrypoint:'index.html',payload};
 const manifestBytes=json(manifest),manifestDigest=await sha256(manifestBytes);
 // Actual distributed files; build-only packages deliberately not listed as runtime dependencies.
 const sbom={bomFormat:'CycloneDX',specVersion:'1.6',version:1,metadata:{component:{type:'application',name:'Preservation Atlas',version:manifestDigest,'bom-ref':'atlas'},properties:[{name:'ragbaz:inventory-scope',value:'distributed payload files; browser provided by environment; no external runtime packages claimed by installed profile'}]},components:payload.map(p=>({type:'file',name:p.name,'bom-ref':'file:'+p.name,hashes:[{alg:'SHA-256',content:p.digest.slice(7)}]}))};
 const sbomBytes=json(sbom);
 const provenance={_type:'https://in-toto.io/Statement/v1',subject:[{name:'META-INF/package.json',digest:{sha256:manifestDigest}}],predicateType:'https://ragbaz.cc/contracts/artifact-build-observation/v1',predicate:{schema:'ragbaz.artifact-build-observation/1',trust:'unsigned-self-observation',inputs,build,sbom:{sha256:await sha256(sbomBytes)},outputs:payload,claims:[{kind:'inferred',text:'Browser PWA compatibility requires independent runtime tests; a build is not an installation or recovery observation.'}]}};
 files.set('META-INF/package.json',manifestBytes);files.set('META-INF/sbom.cdx.json',sbomBytes);files.set('META-INF/provenance.intoto.json',json(provenance));
 return {manifestDigest,sbomDigest:await sha256(sbomBytes),provenanceDigest:await sha256(files.get('META-INF/provenance.intoto.json'))};
}
export async function archiveStatement(zip,evidence,sourceDigest,name='deliverable.zip'){
 return {_type:'https://in-toto.io/Statement/v1',subject:[{name,digest:{sha256:await sha256(zip)}}],predicateType:'https://ragbaz.cc/contracts/artifact-package-observation/v1',predicate:{trust:'unsigned-self-observation',source_archive_sha256:sourceDigest,manifest_sha256:evidence.manifestDigest,sbom_sha256:evidence.sbomDigest,provenance_sha256:evidence.provenanceDigest}};
}
