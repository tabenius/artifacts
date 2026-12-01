import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const fixture = new URL('./fixtures/ragbaz-common/', import.meta.url);
test('artifact producer passes exact pinned independent common consumer offline', async () => {
  const pin = JSON.parse(await readFile(new URL('PIN.json', fixture), 'utf8'));
  assert.equal(pin.repository, 'tabenius/ragbaz-common');
  assert.match(pin.commit, /^[a-f0-9]{40}$/);
  assert.deepEqual(Object.keys(pin.files).sort(), [
    'src/content/oci-inspection.js', 'src/content/oci-layout-browser.js',
  ]);
  for (const [path, expected] of Object.entries(pin.files)) {
    const bytes = await readFile(new URL(path, fixture));
    assert.equal(createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex'), expected);
  }
  const output = execFileSync(process.execPath, [
    fileURLToPath(new URL('../scripts/test-oci-consumer.mjs', import.meta.url)),
    fileURLToPath(fixture),
  ], {encoding: 'utf8'});
  assert.match(output, /read-only preview: passed/);
});
