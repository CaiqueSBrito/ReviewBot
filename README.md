# ReviewBot

ReviewBot is a Python 3.12+ GitHub Action that reviews pull requests and maintains one comment per PR. It combines deterministic checks with optional OpenRouter inference using `openai/gpt-4.1-mini`. Findings include severity, file, new-file line, a short explanation, and a suggested next step. A human owns the merge decision.

[Read the bot’s review on PR #1](https://github.com/CaiqueSBrito/ReviewBot/pull/1#issuecomment-8207654390) · [Try the discount calculation](https://caiquesbrito-ai.higgsfield.app/)

## What the reviewer caught

The demo PR defines `10` as a 10% discount. For a $100 subtotal, the proposed function returns **−$900** instead of **$90**. The AI identified the unit error on line 8. A local rule flagged the debug print on line 7.

```diff
-    print(subtotal)
-    return subtotal * (1 - discount_percent)
+    return subtotal * (1 - discount_percent / 100)
```

The comment puts high-severity findings first and shows at most 30. Local rules check added lines for debug output (`print` / `console.log`), unresolved `TODO` / `FIXME` markers and bare `except Exception:` handlers. Changed code is never executed or imported.

## Architecture and trust boundaries

1. `CI` tests pull requests with read-only permissions. When CI completes, `review.yml` runs separately via `workflow_run`. It resolves the upstream commit through the GitHub API, skipping draft, closed, stale or ambiguous PRs, and checks the head again before posting.
2. **The second workflow is privileged.** It checks out only the trusted default-branch revision, never the PR head. It does not download CI artifacts, restore caches, or execute PR code. ReviewBot reads the diff through GitHub's API, caps it at 300 KB, and treats it as untrusted input. Keep the two jobs isolated.
3. The workflow provides `OPENROUTER_API_KEY` only to the trusted implementation step and only when the PR head repository is the same repository. Forks receive deterministic checks only; no secret is exposed to them. The GitHub token is used only for GitHub API requests and is never sent to OpenRouter. AI input contains at most 6,000 bytes of numbered additions; response reads are capped at 128 KB, each finding must map to an actual added line, and model text is sanitized before display. Model safeguards are not a security boundary.
4. The bot finds its comment using a stable HTML marker and patches that comment on subsequent PR updates, creating it only when absent.

Permissions are `contents: read` and `pull-requests: write`. Configure the repository secret `OPENROUTER_API_KEY` for paid inference; the workflow has no local model download or runner-hosted inference. Inference failure, missing key, fork PRs, or input over budget fall back to deterministic results. If OpenRouter returns `usage.cost`, the workflow prints that numeric per-call cost to Actions logs.

## Use in a repository

Copy `reviewbot/` and `.github/workflows/review.yml` onto the default branch. Set `workflows: [CI]` to the name of your read-only pull request workflow. Enable Actions on an Ubuntu runner and add an `OPENROUTER_API_KEY` repository secret. No third-party Python dependencies are required.

## Local CLI

Offline deterministic review:

```sh
python3.12 -m reviewbot.cli changes.diff
cat changes.diff | python3.12 -m reviewbot.cli -
```

Optional OpenRouter-assisted review (uses the same fixed endpoint and model):

```sh
OPENROUTER_API_KEY=... python3.12 -m reviewbot.cli --ai changes.diff
```

If inference is unavailable, the CLI prints deterministic findings and a clearly labeled fallback status. It never runs the contents of the diff.

## Tests and container

```sh
python3.12 -m unittest discover -s tests -v
```

The optional container wraps the CLI (diff input is mounted, not copied into the image):

```sh
docker build -t reviewbot .
docker run --rm -i -v "$PWD:/work:ro" -w /work reviewbot changes.diff
```

## Sample benign PR diff

The demo PR uses a whole percentage as a fraction. For a $100 order with a 10% discount, the function returns −$900 instead of $90. In trials on this diff, Gemini 2.5 Flash Lite missed the bug, and GPT-4.1 nano sometimes suggested returning the discount itself. GPT-4.1 mini suggested `subtotal * (1 - discount_percent / 100)` at a reported cost of $0.0001516 for one review. This is a single example, not an accuracy estimate.

```diff
diff --git a/examples/order_total.py b/examples/order_total.py
--- /dev/null
+++ b/examples/order_total.py
@@ -0,0 +1,8 @@
+"""Small, intentionally flawed fixture for the ReviewBot demonstration PR."""
+
+
+def discounted_total(prices, discount_percent):
+    """Return the subtotal after applying a percentage discount (10 means 10%)."""
+    subtotal = sum(prices)
+    print(subtotal)
+    return subtotal * (1 - discount_percent)
```

## Limitations

Checks can miss defects or flag intentional patterns. AI responses can be wrong or affected by adversarial text despite prompt and output constraints. The model sees added lines only, not removed or unchanged context. Diffs over 300 KB are rejected; GitHub may omit binary or unusually large patches. Paid inference is limited to same-repository PRs; fork PRs are deterministic-only. ReviewBot is not a substitute for CI, static analysis, security review, or human judgment.
