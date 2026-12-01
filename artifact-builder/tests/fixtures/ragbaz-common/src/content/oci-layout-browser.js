/**
 * Browser-local OCI layout verifier. No network, storage, execution or publishing.
 * Accepts File objects selected from an extracted OCI image-layout directory.
 */
const digestRE = /^sha256:[0-9a-f]{64}$/;
const MAX_INDEX = 1024 * 1024;
const MAX_MANIFEST = 4 * 1024 * 1024;
const MAX_BLOB = 128 * 1024 * 1024;
const MAX_ITEMS = 256;
const MAX_FILES = 1024;
const MAX_TOTAL_BYTES = 256 * 1024 * 1024;
const MANIFEST_TYPE = 'application/vnd.oci.image.manifest.v1+json';
const decoder = new TextDecoder('utf-8', {fatal: true});
function object(bytes, label) {
  let value;
  try { value = JSON.parse(decoder.decode(bytes)); } catch { throw new Error('Invalid ' + label + ' JSON'); }
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid ' + label + ' object');
  return value;
}
function descriptor(value, limit) {
  if (!value || typeof value !== 'object' || Array.isArray(value) ||
      typeof value.digest !== 'string' || !digestRE.test(value.digest) ||
      typeof value.mediaType !== 'string' || !value.mediaType ||
      !Number.isSafeInteger(value.size) || value.size < 0 || value.size > limit)
    throw new Error('Invalid OCI descriptor');
}
async function sha256(bytes) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return 'sha256:' + [...new Uint8Array(digest)].map(x => x.toString(16).padStart(2, '0')).join('');
}
function normalizedPath(file) {
  const path = (file.webkitRelativePath || file.name).replaceAll('\\', '/');
  const parts = path.split('/');
  if (parts.some(p => !p || p === '.' || p === '..')) throw new Error('Unsafe OCI file path');
  if (parts.length === 1) return parts[0];
  // Directory picker paths are prefixed by exactly one selected root folder.
  // Never search for an embedded 'oci-layout' segment or silently strip more.
  return parts.slice(1).join('/');
}
export async function inspectOciFiles(files) {
  if (!globalThis.crypto?.subtle) throw new Error('Secure browser context required for SHA-256');
  const selected = Array.from(files);
  if (!selected.length) throw new Error('No OCI layout files selected');
  if (selected.length > MAX_FILES) throw new Error('Too many OCI files');
  const map = new Map();
  let totalBytes = 0;
  for (const file of selected) {
    if (!Number.isSafeInteger(file.size) || file.size < 0 || file.size > MAX_BLOB) throw new Error('Oversized or invalid OCI file');
    totalBytes += file.size;
    if (totalBytes > MAX_TOTAL_BYTES) throw new Error('OCI layout exceeds 256 MiB inspection budget');
    const path = normalizedPath(file);
    if (map.has(path)) throw new Error('Duplicate OCI file path');
    map.set(path, file);
  }
  const verified = new Set();
  const verifiedBytes = new Map();
  const manifestDigests = new Set();
  async function read(path, limit) {
    const file = map.get(path);
    if (!file || file.size > limit) throw new Error('Missing or oversized OCI file: ' + path);
    const bytes = new Uint8Array(await file.arrayBuffer());
    if (bytes.length !== file.size || bytes.length > limit) throw new Error('OCI file size mismatch');
    return bytes;
  }
  async function blob(desc, limit) {
    descriptor(desc, limit);
    const path = 'blobs/sha256/' + desc.digest.slice(7);
    const file = map.get(path);
    if (!file || file.size !== desc.size || file.size > limit) throw new Error('OCI blob size mismatch');
    if (verified.has(desc.digest) && (limit !== MAX_MANIFEST || verifiedBytes.has(desc.digest))) return verifiedBytes.get(desc.digest) ?? null;
    const bytes = await read(path, limit);
    if (bytes.length !== desc.size || await sha256(bytes) !== desc.digest)
      throw new Error('OCI blob digest or size mismatch');
    verified.add(desc.digest);
    // Manifests are small and may be needed as structured JSON; never cache layers.
    if (limit === MAX_MANIFEST) verifiedBytes.set(desc.digest, bytes);
    return bytes;
  }
  if (object(await read('oci-layout', 4096), 'layout').imageLayoutVersion !== '1.0.0')
    throw new Error('Unsupported OCI layout');
  const index = object(await read('index.json', MAX_INDEX), 'index');
  if (index.schemaVersion !== 2 || (index.mediaType != null && index.mediaType !== 'application/vnd.oci.image.index.v1+json') ||
      !Array.isArray(index.manifests) || index.manifests.length > MAX_ITEMS)
    throw new Error('Invalid OCI index');
  if (!index.manifests.length) throw new Error('OCI index contains no manifests');
  const artifacts = [];
  const descriptors = new Map();
  for (const desc of index.manifests) {
    descriptor(desc, MAX_MANIFEST);
    if (manifestDigests.has(desc.digest)) throw new Error('Duplicate OCI manifest digest');
    manifestDigests.add(desc.digest);
    if (desc.mediaType !== MANIFEST_TYPE) throw new Error('Unsupported OCI manifest media type');
    const manifest = object(await blob(desc, MAX_MANIFEST), 'manifest');
    if (manifest.schemaVersion !== 2 || (manifest.mediaType != null && manifest.mediaType !== MANIFEST_TYPE) ||
        (manifest.artifactType != null && (typeof manifest.artifactType !== 'string' || manifest.artifactType.length > 512)) ||
        !Array.isArray(manifest.layers) || manifest.layers.length > MAX_ITEMS)
      throw new Error('Invalid OCI manifest');
    if (manifest.config?.mediaType !== 'application/vnd.oci.empty.v1+json' &&
        manifest.config?.mediaType !== 'application/vnd.oci.image.config.v1+json')
      throw new Error('Unsupported OCI configuration media type');
    await blob(manifest.config, MAX_BLOB);
    for (const layer of manifest.layers) await blob(layer, MAX_BLOB);
    descriptors.set(desc.digest, desc);
    const subject = manifest.subject ?? null;
    if (subject !== null) descriptor(subject, MAX_BLOB);
    artifacts.push({
      digest: desc.digest, artifactType: manifest.artifactType ?? null, subject,
      layers: manifest.layers.map(layer => ({digest: layer.digest, mediaType: layer.mediaType, size: layer.size})),
      integrity: 'verified', signature: 'not-verified', identity: 'not-verified',
      trust: 'not-assessed', publication: 'not-authorized', referrers: []
    });
  }
  const byDigest = new Map(artifacts.map(x => [x.digest, x]));
  for (const item of artifacts) {
    if (!item.subject) item.subjectStatus = 'none';
    else if (!descriptors.has(item.subject.digest)) item.subjectStatus = 'unresolved';
    else {
      const target = descriptors.get(item.subject.digest);
      if (target.size !== item.subject.size || target.mediaType !== item.subject.mediaType)
        throw new Error('OCI subject descriptor mismatch');
      item.subjectStatus = 'verified-local-association';
      byDigest.get(item.subject.digest).referrers.push(item.digest);
    }
  }
  for (const item of artifacts) {
    item.referrers.sort();
    const visited = new Set();
    let current = item;
    while (current.subjectStatus === 'verified-local-association') {
      if (visited.has(current.digest)) throw new Error('Cyclic OCI subject graph');
      visited.add(current.digest);
      current = byDigest.get(current.subject.digest);
    }
  }
  return {schemaVersion: 'ragbaz.oci-inspection/v1', artifacts};
}
