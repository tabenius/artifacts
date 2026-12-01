#!/usr/bin/env node
// Local cross-repository conformance. Supply a reviewed clean common checkout;
// never fetch or execute code from a package-supplied URL.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {webcrypto} from 'node:crypto';
import {buildOciLayout} from '../src/oci-layout.js';
globalThis.crypto ??= webcrypto;
const [common] = process.argv.slice(2);
if (!common) throw Error('Supply reviewed ragbaz-common checkout path');
const {inspectOciFiles} = await import(pathToFileURL(resolve(common, 'src/content/oci-layout-browser.js')));
const {previewOciImport} = await import(pathToFileURL(resolve(common, 'src/content/oci-inspection.js')));
const encode = x => new TextEncoder().encode(x);
const layout = await buildOciLayout({zip: encode('opaque zip fixture'), sbom: encode('{}'), statement: encode('{"fixture":true}')});
const files = [...layout.files].map(([path, bytes]) => ({
  name: path.split('/').at(-1), webkitRelativePath: 'fixture/' + path,
  size: bytes.length, arrayBuffer: async () => Uint8Array.from(bytes).buffer,
}));
const report = await inspectOciFiles(files);
const preview = previewOciImport(report);
assert.equal(preview.artifacts.length, 3);
const base = preview.artifacts.find(x => x.digest === layout.primary.digest);
assert.deepEqual(base.referrerDigests, layout.referrers.map(x => x.digest).sort());
assert.equal(preview.actions.importContent, false);
assert.equal(preview.actions.publish, false);
assert.ok(preview.artifacts.every(x => x.publication === 'not-authorized'));
const selected = files.find(x => x.webkitRelativePath.startsWith('fixture/blobs/') && x.size > 2);
const altered = {...selected, arrayBuffer: async () => new Uint8Array(selected.size).buffer};
await assert.rejects(inspectOciFiles(files.map(f => f === selected ? altered : f)));
console.log('Artifact producer -> common browser verifier -> read-only preview: passed');
