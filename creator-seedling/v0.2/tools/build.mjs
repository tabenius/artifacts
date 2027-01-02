#!/usr/bin/env node
/** Node-only, dependency-free *build-time* packaging. Generated HTML executes in browsers. */
import { readFile, writeFile } from 'node:fs/promises';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { Script } from 'node:vm';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const TARGET = resolve(ROOT, '..', 'ragbaz-creator-seedling-v0.2.zip');
const OUT_HTML = 'creator-offline.html';
const MANIFEST = 'manifest.sha256.json';
const SOURCE_FILES = [
  'index.html', 'README.md', 'src/contracts.mjs', 'src/app.mjs',
  'src/midi-import.mjs', 'tests/contracts.test.mjs', 'tests/midi-import.test.mjs',
  'docs/HANDOFF.md', 'docs/POLYPHONIC-MIDI.md', 'tools/build.mjs'
];
const ARCHIVE_ROOT = 'creator-seedling-v0.2/';
const stamp = [2027, 1, 2, 12, 0, 0];
const check = (v, message) => { if (!v) throw new Error(message); };
const toBytes = (s) => Buffer.from(s, 'utf8');
const sum = (b) => createHash('sha256').update(b).digest('hex');
const read = (p) => readFile(join(ROOT, p));
const u16 = (n) => { const b=Buffer.alloc(2); b.writeUInt16LE(n); return b; };
const u32 = (n) => { const b=Buffer.alloc(4); b.writeUInt32LE(n>>>0); return b; };
const CRC_TABLE = Uint32Array.from({length:256}, (_,i)=>{
  let c=i;
  for(let n=0;n<8;n++) c=(c&1)?(0xedb88320^(c>>>1)):(c>>>1);
  return c>>>0;
});
function crc32(buf) {
  let c=0xffffffff;
  for(const x of buf)c=CRC_TABLE[(c^x)&255]^(c>>>8);
  return (c^0xffffffff)>>>0;
}
function zipStore(records) {
  const local=[], central=[];
  let offset=0;
  const dosTime=(stamp[3]<<11)|(stamp[4]<<5)|(stamp[5]>>1);
  const dosDate=((stamp[0]-1980)<<9)|(stamp[1]<<5)|stamp[2];
  for(const [name,data] of records) {
    check(!name.includes('..') && !name.startsWith('/'), `unsafe archive path: ${name}`);
    const path=toBytes(name), size=data.length, crc=crc32(data);
    check(path.length<=65535 && size<=0xffffffff, 'ZIP32 limit exceeded');
    const header=Buffer.concat([
      u32(0x04034b50),u16(20),u16(0x800),u16(0),u16(dosTime),u16(dosDate),
      u32(crc),u32(size),u32(size),u16(path.length),u16(0),path
    ]);
    local.push(header,data);
    central.push(Buffer.concat([
      u32(0x02014b50),u16(20),u16(20),u16(0x800),u16(0),u16(dosTime),u16(dosDate),
      u32(crc),u32(size),u32(size),u16(path.length),u16(0),u16(0),u16(0),u16(0),u32(0),u32(offset),path
    ]));
    offset+=header.length+size;
  }
  const directory=Buffer.concat(central);
  check(offset+directory.length<=0xffffffff && records.length<=65535, 'ZIP32 directory limit');
  const end=Buffer.concat([
    u32(0x06054b50),u16(0),u16(0),u16(records.length),u16(records.length),
    u32(directory.length),u32(offset),u16(0)
  ]);
  return Buffer.concat([...local,directory,end]);
}
function inlineModule(source, imports, label) {
  let result=source;
  for(const declaration of imports) {
    check(result.includes(declaration), `${label}: missing expected import ${declaration}`);
    result=result.replace(declaration, '');
  }
  check(!/^\s*(?:import|export)\s/m.test(result), `${label}: unexpected module import/export`);
  return result;
}
async function inputs() {
  const records = new Map();
  for (const p of SOURCE_FILES) records.set(p, await read(p));
  return records;
}
async function renderStandalone(records) {
  const scriptTag='<script type="module" src="./src/app.mjs"></script>';
  const html=records.get('index.html').toString('utf8');
  check(html.includes(scriptTag), 'missing Creator application script marker');
  const contracts=inlineModule(records.get('src/contracts.mjs').toString('utf8').replace(/^export\s+(?=(?:const|function)\b)/gm,''), [],'contracts');
  const midi=inlineModule(records.get('src/midi-import.mjs').toString('utf8').replace(/^export\s+(?=(?:const|function)\b)/gm,''), [],'MIDI');
  const app=inlineModule(records.get('src/app.mjs').toString('utf8'), [
    "import {createWorkspace,validateWorkspace,layoutRects,assertTiling,migrateLegacy,sourceDocument,LAYOUTS} from './contracts.mjs';",
    "import {parseStandardMidi,polyphonyDocument,flattenedPolyphonicNotes,validatePolyphony} from './midi-import.mjs';"
  ],'app');
  check(!/^export\s/m.test(contracts+midi+app),'unexpected export in standalone bundle');
  // Inline, classic script: no module resolution, imports, network, or Node APIs at runtime.
  const standalone=html.replace(scriptTag,`<script>\n${contracts}\n${midi}\n${app}\n</script>`);
  check(!standalone.includes(scriptTag) && standalone.includes('function parseStandardMidi('), 'standalone assembly failed');
  const inline=standalone.match(/<script>([\s\S]*?)<\/script>/);
  check(inline, 'missing inline script');
  new Script(inline[1], {filename:'creator-offline.inline.js'});
  return toBytes(standalone);
}
async function payloads() {
  const records=await inputs();
  records.set(OUT_HTML,await renderStandalone(records));
  const entries=[...records.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0);
  const manifest={schema:'ragbaz.creator-artifact-manifest/v1',artifact:'RAGBAZ Creator / Seedling v0.2',files:{}};
  for(const [p,data] of entries)manifest.files[p]={sha256:sum(data),bytes:data.length};
  records.set(MANIFEST,toBytes(JSON.stringify(manifest,null,2)+'\n'));
  return records;
}
async function build() {
  const payload=await payloads();
  await writeFile(join(ROOT,OUT_HTML),payload.get(OUT_HTML));
  await writeFile(join(ROOT,MANIFEST),payload.get(MANIFEST));
  const ordered=[...payload.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0);
  const bytes=zipStore(ordered.map(([path,data])=>[ARCHIVE_ROOT+path,data]));
  await writeFile(TARGET,bytes);
  console.log(`Created ${TARGET} (${bytes.length} bytes, ${ordered.length} files)`);
}
async function verify() {
  const payload=await payloads();
  for(const p of [OUT_HTML,MANIFEST])check((await read(p)).equals(payload.get(p)), `generated ${p} differs from source`);
  const entries=[...payload.entries()].sort(([a],[b])=>a<b?-1:a>b?1:0);
  const expected=zipStore(entries.map(([p,b])=>[ARCHIVE_ROOT+p,b]));
  const actual=await readFile(TARGET);
  check(actual.equals(expected),'ZIP integrity or reproducibility mismatch');
  const manifest=JSON.parse(payload.get(MANIFEST).toString('utf8'));
  for(const [p,meta] of Object.entries(manifest.files)){
    const bytes=payload.get(p);
    check(bytes.length===meta.bytes&&sum(bytes)===meta.sha256,`manifest mismatch: ${p}`);
  }
  check(!payload.get(OUT_HTML).toString('utf8').includes('src="./src/app.mjs"'), 'browser artifact has external app dependency');
  console.log(`Verified ${entries.length} files, digests, byte-for-byte deterministic ZIP and standalone HTML`);
}
const mode=process.argv[2]??'build';
try {
  if(mode==='build')await build();
  else if(mode==='verify')await verify();
  else throw new Error('Usage: node tools/build.mjs [build|verify]');
}catch(error){console.error(error.message);process.exitCode=1;}
