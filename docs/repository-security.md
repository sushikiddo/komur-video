# Repository access and credential protection

The repository is private. Access is intended for its owner, `sushikiddo`, only.
Do not invite collaborators, add deploy keys or webhooks, publish source archives,
or change visibility unless the owner explicitly requests it. Original project
source is governed by the root license; third-party code and assets retain their
own licenses and attribution requirements.

## Verified access settings (2026-11-28)

The authenticated GitHub audit found the repository private and the owner as the
only collaborator, with administrator access. There were no pending invitations,
deploy keys, or webhooks. GitHub Actions defaults to read-only repository access
and cannot approve pull requests. Vulnerability alerts were enabled. Main branch
protection applies to administrators and disallows force pushes and deletion.

There were no forks. GitHub rejected changing `allow_forking` because that setting
can only be changed for organization-owned private repositories. This personal
private repository uses its access list to deny outside access. Privacy does not
erase copies someone already downloaded, prevent copying by an authorized
account, or secure a compromised owner account or computer. Use owner-account
two-factor authentication and review authorized applications/sessions separately.
These settings are a dated snapshot, not continuous monitoring.

## Audit scope and results (2026-11-28)

- Scanned 79 reachable commits and 534 unique history blobs: no suspected provider
  tokens, private keys, or credential assignments were found.
- Exact comparison against one nonplaceholder credential from the available local
  original-project `.env` found no matches in 269 current nonignored files or any
  of the 534 history blobs. The credential existed only in memory during comparison
  and was never printed or saved into an audit artifact.
- No tracked `.env*`, `.pem`, `.key`, or credential-named files were found.
- Test values and environment-variable references are placeholders, not exposed
  operational credentials. No history rewrite or key revocation was warranted by
  this audit. A clean scan cannot prove that every possible secret format is absent.

Counts describe the audited checkout before this guard's final documentation and
CI files were added. History includes reachable local refs, not unreachable Git
objects, deleted remote refs, old clones, GitHub account secrets, or external
service logs. The source and local credential values were not uploaded to a
third-party scanning service.

## Local guard

The standard-library-only guard emits path, line, type and historical commit
identifiers. It never emits matched values or source snippets. It checks common
provider token formats, private-key headers, URL/bearer credentials and literal
credential assignments. `.env` and `.env.*` files must remain untracked, except
`.env.example`, `.env.sample` and `.env.template`, whose values are still scanned.
Ignored local `.env` content is not opened by the normal guard.

From the repository root:

```sh
python tools/secret_guard.py --tree
python tools/secret_guard.py --history
python tools/secret_guard.py --staged
python -m unittest discover -s tests -p test_secret_guard.py
```

`--staged` scans the actual index versions of added/changed files, so an unstaged
edit cannot hide an indexed credential. `--tree` checks tracked and nonignored
working files. `--history` checks every unique reachable blob and refuses shallow
clones; fetch the complete history first. UTF-8 and BOM-marked UTF-16 text are
supported. Binary files with NUL bytes are excluded from pattern matching.
The exit status is 0 for clean, 1 for suspected credentials, and 2 for an
incomplete scan. Findings are review items, not confirmation that a key is live.

Install the optional hook once per clone:

```sh
git config --local core.hooksPath .githooks
```

On POSIX systems also ensure `.githooks/pre-commit` is executable (`chmod +x
.githooks/pre-commit`). Hooks can be bypassed and are an early local check. CI
independently scans current files and full history with read-only permissions,
no provider credentials, and a checkout action pinned to a commit. Do not insert
live credentials into tests to exercise the guard.

## If a real credential is found

Revoke or rotate it at its provider first. Remove it from current files, assess
who could access the repository, then coordinate any necessary history rewrite
and cleanup of old clones/artifacts. Deleting the current line alone does not
remove history or invalidate a credential. Keep diagnostics redacted. Store local
values in ignored environment files and production values in the relevant
service's secret store; never put them in browser JavaScript or published HTML.
