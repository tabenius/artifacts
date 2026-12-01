import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {resolve,dirname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {deflateSync} from 'node:zlib';
import {renderDocument,escapeHTML} from '../src/content/markdoc-ragbaz.js';
import {LAB_IDS} from '../src/content/preservation-models.js';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const pngChunk=(type,data)=>{const t=Buffer.from(type);const body=Buffer.concat([t,data]);let crc=0xffffffff;for(const b of body){crc^=b;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}const header=Buffer.alloc(4),tail=Buffer.alloc(4);header.writeUInt32BE(data.length);tail.writeUInt32BE((crc^0xffffffff)>>>0);return Buffer.concat([header,body,tail]);};
function icon(size){const h=Buffer.alloc(13);h.writeUInt32BE(size,0);h.writeUInt32BE(size,4);h[8]=8;h[9]=2;const raw=Buffer.alloc(size*(size*3+1));for(let y=0;y<size;y++)for(let x=0;x<size;x++){const dx=x/size-.5,dy=y/size-.5,r=Math.hypot(dx,dy);const ring=Math.abs(r-.29)<.025,core=r<.105,bar=Math.abs(dx)<.026&&Math.abs(dy)<.28||Math.abs(dy)<.026&&Math.abs(dx)<.28;const col=ring||core?[234,183,126]:bar?[128,201,216]:[16,28,35];const i=y*(size*3+1)+1+x*3;raw.set(col,i);}return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),pngChunk('IHDR',h),pngChunk('IDAT',deflateSync(raw)),pngChunk('IEND',Buffer.alloc(0))]);}
export async function buildPreservation({output}){
 if(!output)throw Error('output required');const dir=resolve(output);await mkdir(dir,{recursive:true});
 const source=await readFile(resolve(root,'demo/preservation/atlas.md'),'utf8');
 const result=await renderDocument(source,{labs:LAB_IDS});
 if(!result.clean)throw Error(result.diagnostics.join('; '));
 const nav=result.headings.filter(h=>h.level===2).map(h=>'<a href="#'+h.id+'">'+escapeHTML(h.text)+'</a>').join('');
 const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#101c23"><meta name="description" content="Interactive field guide to storage, preservation, evacuation and evidence"><title>The Preservation Atlas · RAGBAZ</title><link rel="manifest" href="./manifest.webmanifest"><link rel="icon" href="./icon-192.png"><link rel="stylesheet" href="./atlas.css"><script type="module" src="./atlas.js"></script></head><body><a class="skip" href="#content">Skip to handbook</a><header class="top"><div class="brand"><span>☉</span> RAGBAZ / field guide 01</div><small id="offline-status" role="status">Preparing offline edition</small></header><div class="layout"><nav aria-label="Chapters"><strong>Contents · ← / → or h / l</strong>'+nav+'</nav><main id="content"><div class="hero-index"><span>8 interactive labs</span><span>synthetic data</span><span>offline-first</span></div>'+result.html+'<footer>Open educational artifact · <a href="./atlas.md" download>Markdoc source</a> · <a href="./release.json">Build identities</a> · <a href="https://github.com/tabenius/ragbaz-common">RAGBAZ Common</a></footer></main></div></body></html>';
 const manifest={id:'./',name:'The Preservation Atlas',short_name:'Preservation',start_url:'./',scope:'./',display:'standalone',background_color:'#101c23',theme_color:'#101c23',icons:[192,512].map(size=>({src:'./icon-'+size+'.png',sizes:size+'x'+size,type:'image/png',purpose:'any'}))};
 const files={'index.html':Buffer.from(html),'atlas.md':Buffer.from(source),'manifest.webmanifest':Buffer.from(JSON.stringify(manifest,null,2)+'\n'),'icon-192.png':icon(192),'icon-512.png':icon(512)};
 for(const [dest,src] of Object.entries({'atlas.css':'demo/preservation/atlas.css','atlas.js':'demo/preservation/atlas.js','models.js':'src/content/preservation-models.js','dom.js':'src/widgets/dom.js','keyboard.js':'src/widgets/keyboard-contract.js'}))files[dest]=await readFile(resolve(root,src));
 const hashes=Object.fromEntries(Object.entries(files).map(([name,bytes])=>[name,sha(bytes)]));
 const sw=await readFile(resolve(root,'demo/preservation/sw.js'),'utf8');
 const release=sha(JSON.stringify({files:hashes,workerTemplate:sha(sw)}));
 files['release.json']=Buffer.from(JSON.stringify({schema:'ragbaz.educational-artifact/1',release,source_sha256:hashes['atlas.md'],worker_template_sha256:sha(sw),files:hashes},null,2)+'\n');
 hashes['release.json']=sha(files['release.json']);
 files['sw.js']=Buffer.from(sw.replace('/*RELEASE*/null',JSON.stringify(release)).replace('/*ASSETS*/{}',JSON.stringify(hashes)));
 for(const [name,bytes] of Object.entries(files))await writeFile(resolve(dir,name),bytes);
 return {directory:dir,release,files:Object.keys(files)};
}
if(import.meta.url===pathToFileURL(process.argv[1]||'').href){if(process.argv.length!==4||process.argv[2]!=='--output')throw Error('Use --output directory');console.log(await buildPreservation({output:process.argv[3]}));}
