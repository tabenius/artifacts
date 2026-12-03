# Local handoff for Forge product discovery

## Get the review branch

Use a fresh checkout for a model session. The fixture and checks need Bash
and Python 3 and run without a Forge account, Docker, credentials, or network
access after checkout. The existing Forge contract suite also uses
`jsonschema==4.26.0`.

```sh
git clone https://github.com/tabenius/artifacts.git artifacts-discovery
cd artifacts-discovery
git fetch origin codex/forge-public-discovery
git switch -c review/forge-public-discovery FETCH_HEAD
git rev-parse HEAD
```

In an existing checkout, fetch the branch and use an isolated worktree.

```sh
git fetch origin codex/forge-public-discovery
git worktree add --detach ../artifacts-discovery FETCH_HEAD
cd ../artifacts-discovery
```

## Run the offline acceptance checks

```sh
python3 -m unittest discover -s Forge/ci -p 'test_discovery.py' -v

evidence_dir=$(mktemp -d)
bash Forge/scripts/check-discovery.sh > "$evidence_dir/discovery-check.json"
python3 -m json.tool "$evidence_dir/discovery-check.json"
```

Expect five passing tests and a report with `scope: offline-bundle` and
`status: passed`. The report lists each checked file's SHA-256 and the
inventory digest. The tests exercise an unapproved sitemap or Markdown
link, mismatched canonical metadata, missing Schema.org identity,
wrong schema ID, and a symlink outside the bundle. Keep the report with
the commit printed by `git rev-parse HEAD`.

To try a real website build, use a prepared directory and a separate,
reviewed inventory. Start with the [synthetic inventory](../contracts/fixtures/discovery/approved.json).
Its `pages` maps canonical URLs to relative HTML paths and optional
`software_type`. Its `sitemaps` lists the root and any child sitemap
files. Its `schemas` maps each public schema URL to its staged JSON file.
Use `references` for explicitly approved external reading links.
Place `llms.txt` at the bundle root. Review the inventory independently
of the generator before passing it to the checker.

```sh
bash Forge/scripts/check-discovery.sh /path/to/website-bundle /path/to/approved.json \
  > "$evidence_dir/discovery-check.json"
```

Exit 1 means a bundle check failed. Exit 2 means the CLI or inventory file
could not be read as specified. Coverage today is the local file graph,
declared schema identity and dialect URL, and the HTML or JSON-LD checks.
Use a deployed, already-approved public URL for HTTP headers, robots and
CDN verification, release checksums, and search or citation probes.

To use the same fixture as a pre-push check, call the following from an
existing hook. Keep the hook installation local to your checkout.

```sh
root=$(git rev-parse --show-toplevel)
bash "$root/Forge/scripts/check-discovery.sh" >/dev/null
```

## OpenCode sessions

For a joint interactive session, run `opencode` at the checkout root and
paste the review prompt below. Choose your configured model in the UI.
For independent review, give each model the same commit, the same prompt,
and a separate session. The available model IDs come from your local
OpenCode configuration.

```sh
opencode models

model='provider/model' # Replace with an ID from opencode models
opencode run --model "$model" \
  --file Forge/docs/PUBLIC-DISCOVERY-PLAN.md \
  --file Forge/docs/OPENCODE-DISCOVERY-HANDOFF.md \
  "Use the Review prompt in the handoff. Run the offline checks and review the current commit."
```

[OpenCode CLI commands](https://opencode.ai/docs/cli/commands/) ·
[Model selection](https://opencode.ai/docs/models/)

### Review prompt

> Review the Forge public discovery preflight at the checked-out commit.
> Run the offline acceptance checks and record the commit, test results,
> and report path. Inspect the URL inventory boundary, source identities,
> publication coverage, and the GitHub/Forgejo workflow and output handling.
> Use a copy of the fixture to reproduce any suspected regression. Keep this
> session local. Leave deployment, mirror placement, secrets, and repository
> visibility to the operator. Report findings with file paths and one
> concrete next patch.

For an implementation session, agree on the patch with the operator first.
The next producer work is to emit an approved two-product bundle from
`www.ragbaz` and feed the same bytes to the checker. Compare the HTML,
Schema.org records, Markdown, resolved schema URLs and release channels.
Preserve sample reports alongside any live observations and label their scope.

## Compare the CI providers on the authorized host

When the checkout is available on the Forge host and you have authorized
credentials there, inspect placement and compare runs for that exact SHA.
The host workflow must already have been scheduled for that revision.

```sh
revision=$(git rev-parse HEAD)
python3 Forge/ci/forge_ci.py placement get tabenius/artifacts
python3 Forge/ci/forge_ci.py observe tabenius/artifacts \
  --workflow forge-discovery.yml --commit "$revision"
```

The GitHub workflow retains the fixture report as an Actions artifact.
The local workflow uses the existing `ragbaz-ci-outputs` runner command,
which associates the report with the job and commit in RustFS. Treat a
missing or unavailable run as missing evidence. Save provider run IDs,
the exact SHA, and the output-manifest or artifact reference. Resolve
placement changes and live dispatches on the authorized host with the
operator before running them.

[Forge CI](../README.md#ci-on-github-locally-or-both) ·
[Discovery plan](PUBLIC-DISCOVERY-PLAN.md)
