import {readFile,readdir,writeFile,mkdir,copyFile} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {build} from 'esbuild';
import {writeZip} from '../src/zip.js';
import {sha256,utf8} from '../src/vfs.js';
import {inventory,json,archiveStatement} from '../src/evidence.js';
import {trusted} from '../src/installed.generated.js';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),repo=resolve(root,'..');
const out=resolve(process.env.BUILDER_OUTPUT||join(root,'dist'));
const deliverables=resolve(process.env.ARTIFACT_OUTPUT||join(root,'dist-releases'));
await mkdir(out,{recursive:true});await mkdir(deliverables,{recursive:true});
const capsule=join(repo,'preservation-atlas/source-capsule');
const source=new Map();for(const name of Object.keys(trusted.source))source.set(name,new Uint8Array(await readFile(join(capsule,name))));
const capsuleZip=await writeZip(source);
const builderSource=new Map();
for(const item of trusted.builderInputs){const bytes=new Uint8Array(await readFile(join(repo,item.path)));if(await sha256(bytes)!==item.sha256)throw Error('builder input changed: '+item.path);builderSource.set(item.path,bytes);}
builderSource.set('builder-source-capsule.json',json({schema:'ragbaz.builder-source-capsule/1',source_identity_sha256:trusted.builderSourceDigest,inputs:trusted.builderInputs,build:'npm ci --prefix preservation-atlas/source-capsule --omit=optional --ignore-scripts; npm ci --prefix artifact-builder --ignore-scripts; npm run build --prefix artifact-builder',scope:'source and resolved build inputs; excludes Node/npm/OS and offline package cache'}));
const builderSourceZip=await writeZip(builderSource);
await writeFile(join(deliverables,'builder-source-capsule.zip'),builderSourceZip);
await writeFile(join(deliverables,'builder-source-capsule.intoto.json'),json({_type:'https://in-toto.io/Statement/v1',subject:[{name:'builder-source-capsule.zip',digest:{sha256:await sha256(builderSourceZip)}}],predicateType:'https://ragbaz.cc/contracts/builder-source-observation/v1',predicate:{trust:'unsigned-self-observation',builder_source_sha256:trusted.builderSourceDigest}}));
await writeFile(join(deliverables,'atlas-source-capsule.zip'),capsuleZip);
await writeFile(join(deliverables,'atlas-source-capsule.intoto.json'),json({_type:'https://in-toto.io/Statement/v1',subject:[{name:'atlas-source-capsule.zip',digest:{sha256:await sha256(capsuleZip)}}],predicateType:'https://ragbaz.cc/contracts/source-observation/v1',predicate:{trust:'unsigned-self-observation',files:await inventory(source)}}));
const html=(await readFile(join(root,'web/index.html'),'utf8')).replace('__CAPSULE__',Buffer.from(capsuleZip).toString('base64'));
const bundle=await build({entryPoints:[join(root,'src/app.js')],bundle:true,format:'esm',platform:'browser',target:'es2022',write:false,metafile:true,minify:true,legalComments:'eof',nodePaths:[join(root,'node_modules')],absWorkingDir:root,outfile:'builder.js'});
const files=new Map([['index.html',utf8(html)],['builder.js',bundle.outputFiles[0].contents],['builder.css',new Uint8Array(await readFile(join(root,'web/builder.css')))],['icon-192.png',new Uint8Array(await readFile(join(repo,'preservation-atlas/icon-192.png')))],['icon-512.png',new Uint8Array(await readFile(join(repo,'preservation-atlas/icon-512.png')))],['manifest.webmanifest',json({name:'RAGBAZ Artifact Builder',short_name:'Builder',id:'./',scope:'./',start_url:'./',display:'standalone',theme_color:'#101c23',background_color:'#101c23',icons:[192,512].map(size=>({src:'./icon-'+size+'.png',sizes:size+'x'+size,type:'image/png'}))})]]);
// esbuild metafile identifies included inputs; do not mistake every lock entry
// for a bundled runtime package. Package attribution covers the installed profile.
const lock=JSON.parse(await readFile(join(root,'package-lock.json'),'utf8'));
const included=new Set();for(const output of Object.values(bundle.metafile.outputs))for(const [input,detail] of Object.entries(output.inputs))if(detail.bytesInOutput>0){const m=input.match(/node_modules\/((?:@[^/]+\/)?[^/]+)/);if(m)included.add(m[1]);}
const components=[];for(const name of [...included].sort()){const p=lock.packages['node_modules/'+name];if(!p)throw Error('unattributed bundled package: '+name);components.push({type:'library',name,version:p.version,'bom-ref':'npm:'+name+'@'+p.version,purl:'pkg:npm/'+name.replace('@','%40')+'@'+p.version,properties:[{name:'ragbaz:lock-integrity',value:p.integrity||'not recorded'}]});}
const pre=await inventory(files);
const swTemplate=await readFile(join(root,'web/sw.js'),'utf8');
const release=await sha256(json({pre,workerTemplate:await sha256(utf8(swTemplate))}));
const assetHashes=Object.fromEntries(pre.map(p=>[p.name,p.digest.slice(7)]));
files.set('sw.js',utf8(swTemplate.replace('/*RELEASE*/null',JSON.stringify(release)).replace('/*ASSETS*/{}',JSON.stringify(assetHashes))));
const payload=await inventory(files);
const manifest={schema:'ragbaz.artifact-package/1',artifactType:'application/vnd.ragbaz.builder.pwa.v1',entrypoint:'index.html',payload};
const manifestBytes=json(manifest),manifestDigest=await sha256(manifestBytes);
const sbom={bomFormat:'CycloneDX',specVersion:'1.6',version:1,metadata:{component:{type:'application',name:'RAGBAZ Artifact Builder',version:'0.1.0','bom-ref':'builder'},properties:[{name:'ragbaz:inventory-scope',value:'esbuild included package inputs and distributed payload files'}]},components:[...components,...payload.map(p=>({type:'file',name:p.name,'bom-ref':'file:'+p.name,hashes:[{alg:'SHA-256',content:p.digest.slice(7)}]}))]};
const sbomBytes=json(sbom);
const statement={_type:'https://in-toto.io/Statement/v1',subject:[{name:'META-INF/package.json',digest:{sha256:manifestDigest}}],predicateType:'https://ragbaz.cc/contracts/artifact-build-observation/v1',predicate:{schema:'ragbaz.artifact-build-observation/1',trust:'unsigned-self-observation',builder_source_sha256:trusted.builderSourceDigest,inputs:trusted.builderInputs,installed_profile_sha256:trusted.profileDigest,embedded_capsule_sha256:await sha256(capsuleZip),builder_source_capsule_sha256:await sha256(builderSourceZip),build_dependencies:trusted.dependencies,toolchain:{node:process.version},bundled_packages:[...included].sort(),sbom:{sha256:await sha256(sbomBytes)},outputs:payload,claims:[{kind:'inferred',text:'Cross-platform runtime behavior requires separate tests.'}]}};
const provBytes=json(statement);files.set('META-INF/package.json',manifestBytes);files.set('META-INF/sbom.cdx.json',sbomBytes);files.set('META-INF/provenance.intoto.json',provBytes);
for(const [name,bytes] of files){await mkdir(dirname(join(out,name)),{recursive:true});await writeFile(join(out,name),bytes);}
const zip=await writeZip(files);await writeFile(join(deliverables,'builder.zip'),zip);
await writeFile(join(deliverables,'builder.intoto.json'),json(await archiveStatement(zip,{manifestDigest,sbomDigest:await sha256(sbomBytes),provenanceDigest:await sha256(provBytes)},await sha256(builderSourceZip),'builder.zip')));
await copyFile(join(root,'package-lock.json'),join(deliverables,'builder.package-lock.json'));
await writeFile(join(deliverables,'builder.esbuild-metafile.json'),json(bundle.metafile));
console.log('Builder source identity '+trusted.builderSourceDigest+'; archive SHA-256 '+await sha256(zip));
