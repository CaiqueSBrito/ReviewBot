# ReviewBot

ReviewBot is a small Python 3.12+ GitHub Action that reviews pull-request diffs and maintains one concise, actionable issue comment. It combines deterministic checks with optional GitHub Models inference. Findings include severity, file, new-file line, a short explanation, and a suggested next step. It is advisory: a human owns the merge decision.

**Live demo:** [ReviewBot PR #1](https://github.com/CaiqueSBrito/ReviewBot/pull/1).

## Example

A diff containing an added `print(...)` produces a low-severity “Debug output” finding on that added line. The built-in checks look for debug output (`print` / `console.log`), unresolved `TODO` / `FIXME` markers, and newly added bare `except Exception:` handlers. They only inspect added lines and do not execute or import the changed code.

## Architecture and trust boundaries

1. `CI` tests pull requests with read-only permissions. When CI completes, `review.yml` runs separately via `workflow_run`. It resolves the upstream commit through the GitHub API, skipping draft, closed, stale or ambiguous PRs. It checks the head again before posting.
2. **The second workflow is privileged.** It checks out only the trusted default-branch revision, never the PR head. It does not download CI artifacts, restore caches, or execute PR code. ReviewBot reads the diff through GitHub's API, caps it at 300 KB, and treats it as untrusted input. Keep the two jobs isolated.
3. Python runs deterministic checks locally. The same Actions token is used to call the GitHub Models inference endpoint with `models: read`; no user API key is needed. The prompt explicitly treats diff text as data, and model output is bounded, checked against added line numbers, and stripped of markup before display. Model safeguards are not a security boundary.
4. The bot finds its comment using a stable HTML marker and patches that comment on subsequent PR updates, creating it only when absent. This avoids a new bot comment on every synchronize event.

Review permissions: `contents: read` (trusted checkout), `pull-requests: read` (metadata and diff), `issues: write` (comment), and `models: read` (inference). If GitHub Models is unavailable, the comment explicitly reports deterministic-only results. No PAT is required.

## Use in a repository

Copy `reviewbot/` and `.github/workflows/review.yml` onto the default branch. Set `workflows: [CI]` to the name of your read-only pull request workflow. Enable Actions and allow `models: read` for model-assisted review. No third-party Python dependencies are required.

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
