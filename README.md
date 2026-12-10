# ReviewBot

ReviewBot is a small Python 3.12+ GitHub Action that reviews pull-request diffs and maintains one concise, actionable issue comment. It combines deterministic checks with optional GitHub Models inference. Findings include severity, file, new-file line, a short explanation, and a suggested next step. It is advisory: a human owns the merge decision.

**Live demo:** [ReviewBot PR #1](https://github.com/CaiqueSBrito/ReviewBot/pull/1).

## Example

A diff containing an added `print(...)` produces a low-severity “Debug output” finding on that added line. The built-in checks look for debug output (`print` / `console.log`), unresolved `TODO` / `FIXME` markers, and newly added bare `except Exception:` handlers. They only inspect added lines and do not execute or import the changed code.

## Architecture and trust boundaries

1. `.github/workflows/review.yml` runs for opened, reopened, synchronized, or ready-for-review PRs. Drafts are skipped. A per-PR concurrency group prevents simultaneous stale comment updates.
2. The workflow uses `pull_request_target` so a narrowly scoped `GITHUB_TOKEN` can update the PR issue comment, including on eligible fork PRs. **This trigger is privileged.** The workflow checks out exactly the PR base SHA, never the PR head; it never installs or runs PR-provided code. ReviewBot obtains the diff through GitHub's API, caps it at 300 KB, and treats it as untrusted input. Do not add steps that check out the head, source scripts from the diff, or evaluate diff text.
3. Python runs deterministic checks locally. The same Actions token is used to call the GitHub Models inference endpoint with `models: read`; no user API key is needed. The prompt explicitly treats diff text as data, and model output is bounded, checked against added line numbers, and stripped of markup before display. Model safeguards are not a security boundary.
4. The bot finds its comment using a stable HTML marker and patches that comment on subsequent PR updates, creating it only when absent. This avoids a new bot comment on every synchronize event.

Permissions are limited to `contents: read` (base checkout), `pull-requests: read` (PR diff), `issues: write` (comment), and `models: read` (inference). The runner uses the repository's standard GitHub-hosted runner; no PR secrets are exposed. GitHub organization/repository policy may disable Models or restrict token access for fork-originated runs; in that case the deterministic checks still run and the comment clearly says AI was unavailable. The workflow deliberately does not use `pull_request` because its token is read-only for many fork PRs, and does not use a PAT or `workflow_run` hand-off.

## Use in a repository

Copy `reviewbot/` and `.github/workflows/review.yml` into the target repository. The workflow assumes the trusted base revision contains that code. Ensure GitHub Models is available to Actions and that the workflow's `models: read` permission is permitted by repository policy. GitHub Actions must be enabled. No third-party Python dependencies are required.

## Local CLI

Offline deterministic review:

```sh
python3.12 -m reviewbot.cli changes.diff
# or
cat changes.diff | python3.12 -m reviewbot.cli -
```

Optional AI-assisted CLI (requires a GitHub token allowed to use Models and `models: read`):

```sh
GITHUB_TOKEN=... python3.12 -m reviewbot.cli --ai changes.diff
```

If inference is unavailable, the CLI prints the deterministic findings and a clearly labeled fallback status. It never runs the contents of the diff.

## Tests and container

```sh
python3.12 -m unittest discover -s tests -v
```

The optional container wraps the CLI (diff input is mounted, not copied into the image):

```sh
docker build -t reviewbot .
# Run from the ReviewBot project directory so /work contains reviewbot/ and changes.diff.
docker run --rm -i -v "$PWD:/work:ro" -w /work reviewbot changes.diff
```

## Sample benign PR diff

Use this harmless example to trigger the deterministic checks; it only adds temporary diagnostic output and a follow-up marker:

```diff
diff --git a/example.py b/example.py
--- a/example.py
+++ b/example.py
@@ -1,2 +1,4 @@
 def total(values):
+    print("calculating total")
+    # TODO: remove this temporary diagnostic after the UI is verified
     return sum(values)
```

## Limitations

Checks are intentionally small and can miss defects or flag intentional patterns. AI responses can be wrong, unavailable, or affected by adversarial text despite prompt and output constraints. Diff-only review does not establish full-program behavior, inspect unchanged context beyond supplied hunks, or validate tests. Large diffs are rejected rather than partially treated as complete; GitHub may also omit patches for binary or unusually large files. Comment creation/update needs write permission, and inference depends on GitHub Models availability and policy. ReviewBot is not a substitute for CI, static analysis, security review, or human judgment.
