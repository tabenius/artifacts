#!/usr/bin/env node
// Explicit host-side export of existing build outputs. No remote publication.
import {mkdir, open, writeFile} from 'node:fs/promises';
import {dirname, join, resolve} from 'node:path';
import {buildOciLayout} from '../src/oci-layout.js';

const [zipPath, target, ...options] = process.argv.slice(2);
if (!zipPath || !target || options.length % 2)
  throw new Error('Usage: node scripts/oci-export.mjs <archive.zip> <new-layout-directory> [--sbom file] [--statement file]');
const names = new Map([['--sbom', 'sbom'], ['--statement', 'statement']]);
const paths = new Map([['zip', zipPath]]);
for (let i=0; i<options.length; i+=2) {
  const name = names.get(options[i]);
  if (!name || paths.has(name) || !options[i+1]) throw new Error('Unknown or duplicate OCI export option');
  paths.set(name, options[i+1]);
}
const MAX_BLOB = 128 * 1024 * 1024;
const MAX_TOTAL = 255 * 1024 * 1024;
let total = 0;
const input = {};
for (const [name, path] of paths) {
  const file = await open(path, 'r');
  try {
    const stat = await file.stat();
    if (!stat.isFile() || stat.size <= 0 || stat.size > MAX_BLOB || total + stat.size > MAX_TOTAL)
      throw new Error('Invalid or oversized input: ' + name);
    // Exact read budget; never read growing files to EOF.
    const bytes = new Uint8Array(stat.size);
    let offset = 0;
    while (offset < bytes.length) {
      const {bytesRead} = await file.read(bytes, offset, bytes.length - offset, offset);
      if (!bytesRead) throw new Error('Input truncated: ' + name);
      offset += bytesRead;
    }
    const after = await file.stat();
    if (after.size !== stat.size || after.mtimeMs !== stat.mtimeMs)
      throw new Error('Input changed: ' + name);
    input[name] = bytes;
    total += bytes.length;
  } finally { await file.close(); }
}
const layout = await buildOciLayout(input);
const root = resolve(target);
// Refuse any pre-existing output. A failed write is an incomplete directory;
// never overwrite or automatically delete a caller's existing files.
await mkdir(root);
for (const [path, bytes] of layout.files) {
  const destination = join(root, path);
  await mkdir(dirname(destination), {recursive: true});
  await writeFile(destination, bytes, {flag: 'wx'});
}
console.log(JSON.stringify({manifest: layout.primary, referrers: layout.referrers, publication:'not-authorized'}));
