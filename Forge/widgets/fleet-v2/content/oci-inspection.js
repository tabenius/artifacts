/** Read-only boundary for Rebekah's ragbaz.oci-inspection/v1 JSON.
 * This validates a report's shape, NOT its authenticity or OCI blob integrity.
 * The report must come from a trusted local inspector invocation.
 */
export function summarizeOciInspection(report) {
  if (!report || typeof report !== 'object' || Array.isArray(report) ||
      report.schemaVersion !== 'ragbaz.oci-inspection/v1' ||
      !Array.isArray(report.artifacts) || report.artifacts.length > 256) {
    throw new TypeError('Unsupported OCI inspection report');
  }
  const digestPattern = /^sha256:[0-9a-f]{64}$/;
  const seen = new Set();
  const artifacts = report.artifacts.map((entry) => {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry) ||
        (typeof entry.digest !== 'string' || !digestPattern.test(entry.digest)) || seen.has(entry.digest) ||
        entry.integrity !== 'verified' || entry.signature !== 'not-verified' ||
        entry.identity !== 'not-verified' || entry.trust !== 'not-assessed' ||
        entry.publication !== 'not-authorized' ||
        !['none', 'unresolved', 'verified-local-association'].includes(entry.subjectStatus) ||
        !Array.isArray(entry.referrers) || entry.referrers.length > 256 ||
        !entry.referrers.every((d) => typeof d === 'string' && digestPattern.test(d)) ||
        !Array.isArray(entry.layers) || entry.layers.length > 256 ||
        !entry.layers.every(layer => layer && typeof layer === 'object' && !Array.isArray(layer) &&
          typeof layer.digest === 'string' && digestPattern.test(layer.digest) && Number.isSafeInteger(layer.size) && layer.size >= 0) ||
        (entry.subject != null && (!entry.subject || typeof entry.subject !== 'object' ||
          (typeof entry.subject.digest !== 'string' || !digestPattern.test(entry.subject.digest))))) {
      throw new TypeError('Invalid or unsupported OCI inspection artifact');
    }
    seen.add(entry.digest);
    return Object.freeze({
      digest: entry.digest,
      artifactType: typeof entry.artifactType === 'string' && entry.artifactType.length <= 256 ? entry.artifactType : null,
      subjectStatus: entry.subjectStatus,
      referrerCount: entry.referrers.length,
      subjectDigest: entry.subject?.digest ?? null,
      referrerDigests: Object.freeze([...entry.referrers]),
      integrity: 'reported-verified',
      signature: 'not-verified',
      publication: 'not-authorized',
    });
  });
  const digests = new Map(artifacts.map(item => [item.digest, item]));
  for (const item of artifacts) {
    if (item.subjectStatus === 'none' && item.subjectDigest !== null)
      throw new TypeError('OCI subject status conflicts with subject descriptor');
    if (item.subjectStatus !== 'none' && item.subjectDigest === null)
      throw new TypeError('OCI subject status requires a subject descriptor');
    if (item.subjectStatus === 'verified-local-association' && !digests.has(item.subjectDigest))
      throw new TypeError('Verified-local OCI subject is absent from report');
    if (item.subjectStatus === 'unresolved' && digests.has(item.subjectDigest))
      throw new TypeError('Unresolved OCI subject is present in report');
    for (const referrer of item.referrerDigests) {
      const other = digests.get(referrer);
      if (!other || other.subjectDigest !== item.digest || other.subjectStatus !== 'verified-local-association')
        throw new TypeError('OCI referrer relationship is inconsistent');
    }
  }
  for (const item of artifacts) {
    if (item.subjectStatus === 'verified-local-association' &&
        !digests.get(item.subjectDigest).referrerDigests.includes(item.digest))
      throw new TypeError('OCI subject relationship is missing reciprocal referrer');
  }
  for (const item of artifacts) {
    const visited = new Set();
    let current = item;
    while (current.subjectStatus === 'verified-local-association') {
      if (visited.has(current.digest)) throw new TypeError('Cyclic OCI subject relationships');
      visited.add(current.digest);
      current = digests.get(current.subjectDigest);
    }
  }
  return Object.freeze({schemaVersion: report.schemaVersion, artifacts: Object.freeze(artifacts)});
}

/**
 * Safe importer preview model. This is intentionally not an import operation.
 * Unknown artifact types remain inspectable but are never offered as writable pieces.
 */
export function previewOciImport(report) {
  const summary = summarizeOciInspection(report);
  return Object.freeze({
    mode: 'inspection-only',
    title: 'OCI package inspection',
    notice: 'Digest verification was reported by an external inspector. No signature, identity, consent, or publication authorization has been established.',
    actions: Object.freeze({
      inspectMetadata: true,
      importContent: false,
      saveToLibrary: false,
      share: false,
      gift: false,
      sign: false,
      publish: false,
    }),
    artifacts: Object.freeze(summary.artifacts.map((item) => Object.freeze({
      ...item,
      displayName: item.artifactType || 'Unspecified OCI artifact',
      warnings: Object.freeze([
        ...(item.subjectStatus === 'unresolved' ? ['Subject is not present in the inspected layout'] : []),
        'Signature and author identity have not been verified',
        'Import and publication require separate authorization',
      ]),
    }))),
  });
}
