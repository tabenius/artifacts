/** Alpha OCI Image Layout producer for inert, already-built ZIP artifacts.
 * No execution, fetch, signature, publication or persistence. Original bytes only.
 * A caller owns the source/evidence selection and verifies origin independently.
 */
const MANIFEST = 'application/vnd.oci.image.manifest.v1+json';
const INDEX = 'application/vnd.oci.image.index.v1+json';
const EMPTY = 'application/vnd.oci.empty.v1+json';
const ZIP = 'application/zip';
const TYPE = 'application/vnd.ragbaz.portable-zip.v1';
const SBOM = 'application/vnd.cyclonedx+json';
const STATEMENT = 'application/vnd.in-toto+json';
const MAX_TOTAL = 256 * 1024 * 1024;
const MAX_BLOB = 128 * 1024 * 1024;
const encode = value => new TextEncoder().encode(JSON.stringify(value));
async function digest(bytes) {
  return 'sha256:' + Array.from(new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256', bytes)),
    b => b.toString(16).padStart(2, '0')).join('');
}
function selected(value, label) {
  if (!(value instanceof Uint8Array) || value.length === 0 || value.length > MAX_BLOB)
    throw new TypeError('Invalid or oversized ' + label);
  return value;
}
/**
 * Return a Map of relative OCI layout paths to immutable-by-convention byte copies,
 * plus the exact primary and optional referrer manifest descriptors. No host paths.
 * Evidence is caller-supplied original bytes, not a validated or signed attestation.
 */
export async function buildOciLayout({zip, sbom, statement}) {
  if (!globalThis.crypto?.subtle) throw new Error('Web Crypto required');
  const inputs = [[selected(zip, 'ZIP'), ZIP]];
  if (sbom !== undefined) inputs.push([selected(sbom, 'SBOM'), SBOM]);
  if (statement !== undefined) inputs.push([selected(statement, 'statement'), STATEMENT]);
  if (inputs.reduce((sum, [bytes]) => sum + bytes.length, 0) > MAX_TOTAL - 1024 * 1024)
    throw new Error('OCI layout exceeds browser profile budget');
  // Copy every caller-owned input before the first async digest.
  const source = inputs.map(([bytes, type]) => [Uint8Array.from(bytes), type]);
  const files = new Map();
  async function blob(bytes, mediaType) {
    const hash = await digest(bytes);
    files.set('blobs/sha256/' + hash.slice(7), bytes);
    return {mediaType, digest: hash, size: bytes.length};
  }
  const config = await blob(encode({}), EMPTY);
  async function manifest(artifactType, layer, subject) {
    return blob(encode({schemaVersion: 2, mediaType: MANIFEST, artifactType,
      config, layers: [layer], ...(subject ? {subject} : {})}), MANIFEST);
  }
  const primary = await manifest(TYPE, await blob(source[0][0], ZIP));
  const referrers = [];
  for (const [bytes, type] of source.slice(1))
    referrers.push(await manifest(type, await blob(bytes, type), primary));
  files.set('oci-layout', encode({imageLayoutVersion: '1.0.0'}));
  files.set('index.json', encode({schemaVersion: 2, mediaType: INDEX, manifests: [primary, ...referrers]}));
  return {files, primary, referrers};
}
