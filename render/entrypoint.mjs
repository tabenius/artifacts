#!/usr/bin/env node
// Container entrypoint: one document in, one standalone HTML out.
// Deliberately dumb — defaults, path semantics, exit-code mapping and the
// decision to print a path all belong to the caller (rbq), not to the image.
import { readFile, writeFile, rename, unlink } from 'node:fs/promises';
import { resolve, dirname, basename, extname } from 'node:path';
import { tmpdir } from 'node:os';
import { randomUUID } from 'node:crypto';

const APP = '/opt/render/app';
const CONTRACT = JSON.parse(await readFile('/opt/render/contract.json', 'utf8'));
const EXIT = { ok: 0, backend: 1, usage: 64, refused: 65, missing: 66, io: 74 };

const USAGE = `usage: render --input FILE [--output FILE|-] [--meta NAME] [-v|-vv]

  --input FILE     Markdown source (required)
  --output FILE    HTML destination; '-' writes HTML to stdout
                   (default: input path with .html)
  --meta NAME      renderer surface (default: sci-tufte)
  -v, -vv          diagnostics on stderr
  --version        print contract and renderer identity
`;

function usage(message) {
  process.stderr.write(`render: ${message}\n\n${USAGE}`);
  process.exit(EXIT.usage);
}

let input; let output; let meta = 'sci-tufte'; let verbose = 0;
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  const arg = argv[i];
  if (arg === '--input' || arg === '--output' || arg === '--meta') {
    const value = argv[++i];
    if (!value) usage(`${arg} needs a value`);
    if (arg === '--input') input = value;
    if (arg === '--output') output = value;
    if (arg === '--meta') meta = value;
  } else if (/^-v+$/.test(arg)) verbose = Math.min(arg.length - 1, 2);
  else if (arg === '--version') {
    process.stdout.write(`${JSON.stringify(CONTRACT)}\n`);
    process.exit(EXIT.ok);
  } else if (arg === '--help' || arg === '-h') {
    process.stdout.write(USAGE);
    process.exit(EXIT.ok);
  } else usage(`unknown argument: ${arg}`);
}

if (!input) usage('--input is required');
// One short name per surface, so callers never have to know template ids.
const surfaces = new Map(CONTRACT.meta.map(entry => [entry.id, entry.surface]));
if (!surfaces.has(meta)) usage(`unsupported --meta ${meta}; known: ${[...surfaces.keys()].join(', ')}`);
const surfaceId = surfaces.get(meta);

const inputPath = resolve(input);
let source;
try {
  source = await readFile(inputPath);
} catch (error) {
  process.stderr.write(`render: cannot read ${inputPath}: ${error.code || error.message}\n`);
  process.exit(EXIT.missing);
}

const toStdout = output === '-';
const outputPath = toStdout ? null : resolve(output || inputPath.replace(new RegExp(`${extname(inputPath)}$`), '.html'));
if (!toStdout && outputPath === inputPath) usage('--output must differ from --input');

// Surface configuration: the registry the template was designed against, with
// one explicit meta-document id and no remote origins.
const surface = JSON.parse(await readFile(resolve(APP, 'demo/markdoc-ragbaz/registry.json'), 'utf8'));
surface.metaDocument = { id: surfaceId, version: 1 };
surface.policy = { ...surface.policy, origins: [] };

const stamp = randomUUID();
const configPath = resolve(tmpdir(), `.ragbaz-render-${stamp}.json`);
const temporary = toStdout ? null : resolve(dirname(outputPath), `.${basename(outputPath)}.${stamp}.tmp`);
const { buildStandalone } = await import(`${APP}/scripts/build-markdoc-ragbaz.mjs`);

let built;
try {
  await writeFile(configPath, JSON.stringify(surface), { mode: 0o600 });
  built = await buildStandalone({ input: inputPath, config: configPath, fetchSources: false });
} catch (error) {
  process.stderr.write(`render: renderer failed: ${error.message}\n`);
  process.exit(EXIT.backend);
} finally {
  await unlink(configPath).catch(() => {});
}

const diagnostics = built.result.diagnostics || [];
if (diagnostics.length) {
  process.stderr.write(`render: document refused: ${diagnostics.join('; ')}\n`);
  process.exit(EXIT.refused);
}

try {
  if (toStdout) process.stdout.write(built.html);
  else {
    await writeFile(temporary, built.html, { mode: 0o600 });
    await rename(temporary, outputPath);
  }
} catch (error) {
  if (temporary) await unlink(temporary).catch(() => {});
  process.stderr.write(`render: cannot write output: ${error.message}\n`);
  process.exit(EXIT.io);
}

if (verbose) {
  const summary = {
    output: outputPath ?? '-',
    bytes: Buffer.byteLength(built.html),
    sourceSHA256: built.payload.sha256,
    renderSHA256: built.payload.renderSHA256,
    theme: meta,
    renderer: CONTRACT.renderer,
  };
  process.stderr.write(`render: ${JSON.stringify(summary)}\n`);
  if (verbose > 1) {
    process.stderr.write(`render: surface ${JSON.stringify({ id: surfaceId, meta, origins: surface.policy.origins, skeleton: surface.skeleton, implementation: surface.implementation })}\n`);
  }
}
process.exit(EXIT.ok);
