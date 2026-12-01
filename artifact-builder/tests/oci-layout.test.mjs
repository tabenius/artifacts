import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash, webcrypto} from 'node:crypto';
import {buildOciLayout} from '../src/oci-layout.js';
globalThis.crypto ??= webcrypto;
const bytes = s => new TextEncoder().encode(s);
const hash = b => 'sha256:' + createHash('sha256').update(b).digest('hex');
const json = b => JSON.parse(new TextDecoder().decode(b));
function read(layout, desc) {
  const b = layout.files.get('blobs/sha256/' + desc.digest.slice(7));
  assert.ok(b);
  assert.equal(hash(b), desc.digest);
  assert.equal(b.length, desc.size);
  return b;
}
test('exact original bytes, OCI image layout, subject descriptors, deterministic rebuild', async () => {
  // ZIP bytes here are intentionally opaque fixture bytes, not a runnable archive.
  const zip = bytes('original ZIP fixture'), sbom = bytes('{"bomFormat":"CycloneDX"}');
  const statement = bytes('{"_type":"https://in-toto.io/Statement/v1"}');
  const layout = await buildOciLayout({zip, sbom, statement});
  const index = json(layout.files.get('index.json'));
  assert.equal(json(layout.files.get('oci-layout')).imageLayoutVersion, '1.0.0');
  assert.equal(index.schemaVersion, 2);
  assert.deepEqual(index.manifests, [layout.primary, ...layout.referrers]);
  const primary = json(read(layout, layout.primary));
  assert.deepEqual(read(layout, primary.layers[0]), zip);
  assert.deepEqual(json(read(layout, primary.config)), {});
  for (const [i, descriptor] of layout.referrers.entries()) {
    const manifest = json(read(layout, descriptor));
    assert.deepEqual(manifest.subject, layout.primary);
    assert.deepEqual(read(layout, manifest.layers[0]), [sbom, statement][i]);
  }
  for (const [path, content] of layout.files)
    if (path.startsWith('blobs/')) assert.equal(path, 'blobs/sha256/' + hash(content).slice(7));
  const second = await buildOciLayout({zip, sbom, statement});
  assert.deepEqual(second, layout);
});
test('input copies are independent and invalid inputs fail closed', async () => {
  const zip = bytes('original');
  const pending = buildOciLayout({zip});
  zip.fill(0);
  const layout = await pending;
  const manifest = json(read(layout, layout.primary));
  assert.deepEqual(read(layout, manifest.layers[0]), bytes('original'));
  await assert.rejects(buildOciLayout({zip: new Uint8Array()}));
  await assert.rejects(buildOciLayout({zip: bytes('x'), sbom: {}}));
});
