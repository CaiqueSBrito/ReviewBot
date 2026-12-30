import json
import os
import unittest
from unittest.mock import patch

from reviewbot.core import (
    BOT_LOGIN, MARKER, Finding, _current_pr, _dedupe, _http_json, added_lines, ai_review,
    deterministic_review, render_comment, upsert_comment,
)


DIFF = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -4,2 +4,4 @@
 keep = True
+print('inspect')
+TODO: remove after measuring
-old = True
+new = True
diff --git a/lib.py b/lib.py
--- a/lib.py
+++ b/lib.py
@@ -2,0 +3,1 @@
+print('second file')
"""


class DiffReviewTests(unittest.TestCase):
    def test_only_review_unambiguous_live_pr_at_ci_revision(self):
        pr = {"number": 7, "state": "open", "draft": False, "head": {"sha": "abc"},
              "base": {"repo": {"full_name": "org/repo"}}}
        self.assertEqual(_current_pr([pr], "org/repo", "abc"), 7)
        self.assertIsNone(_current_pr([pr], "org/repo", "old"))
        self.assertIsNone(_current_pr([pr], "other/repo", "abc"))
        self.assertIsNone(_current_pr([pr, dict(pr, number=8)], "org/repo", "abc"))
        for change in [{"draft": True}, {"state": "closed"}]:
            self.assertIsNone(_current_pr([pr | change], "org/repo", "abc"))

    def test_maps_added_lines_and_skips_deleted_lines(self):
        self.assertEqual(added_lines(DIFF)[:3], [
            ("app.py", 5, "print('inspect')"),
            ("app.py", 6, "TODO: remove after measuring"),
            ("app.py", 7, "new = True"),
        ])
        self.assertEqual(added_lines(DIFF)[3], ("lib.py", 3, "print('second file')"))

    def test_checks_only_added_lines_and_reports_file_and_line(self):
        findings = deterministic_review(DIFF)
        self.assertEqual([(f.path, f.line, f.title) for f in findings], [
            ("app.py", 5, "Debug output"), ("app.py", 6, "Unresolved marker"),
            ("lib.py", 3, "Debug output"),
        ])
        self.assertTrue(all(f.suggestion for f in findings))

    def test_rule_takes_precedence_only_on_the_same_line_and_file(self):
        rule = deterministic_review(DIFF)[0]
        duplicate = Finding("low", 5, "Noise", "Delete it", "AI", "app.py")
        other = Finding("high", 5, "Wrong unit", "Convert units", "AI", "other.py")
        self.assertEqual(_dedupe([rule, duplicate, other]), [rule, other])

    def test_broad_except_is_reported(self):
        findings = deterministic_review("diff --git a/a.py b/a.py\n+++ b/a.py\n@@ -0,0 +1,4 @@\n+try:\n+    work()\n+except Exception:\n+    pass\n")
        self.assertEqual([(f.line, f.title) for f in findings], [(3, "Broad exception handler")])

    def test_late_high_priority_finding_survives_display_limit(self):
        findings = [Finding("low", i, "Debug output", "Remove print") for i in range(1, 31)]
        findings.append(Finding("high", 31, "Discount error", "Divide by 100", "AI", "order.py"))
        body = render_comment(findings, "completed")
        self.assertLess(body.index("Discount error"), body.index("Debug output"))
        self.assertIn("`order.py:31` · AI review", body)
        self.assertIn("29 low", body)
        self.assertNotIn("unknown file:30`", body)

    def test_empty_diff_renders_friendly_advisory_comment(self):
        body = render_comment([], "not requested")
        self.assertIn(MARKER, body)
        self.assertIn("No actionable findings", body)
        self.assertIn("human review", body)

    @patch("reviewbot.core.urllib.request.urlopen")
    def test_ai_requires_exact_file_and_added_line_and_sanitizes_text(self, mocked):
        response = {"choices": [{"message": {"content": json.dumps({"findings": [
            {"severity": "high", "path": "app.py", "line": 91, "title": "no", "suggestion": "no"},
            {"severity": "high", "path": "other.py", "line": 5, "title": "no", "suggestion": "no"},
            {"severity": "medium", "path": "app.py", "line": 5, "title": "[click](url) @user https://x.invalid <x>", "suggestion": "do `safe`"},
        ]})}}]}
        mocked.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
        result = ai_review(DIFF, "openrouter-secret")
        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer openrouter-secret")
        self.assertEqual(json.loads(request.data)["model"], "openai/gpt-4.1-mini")
        self.assertEqual(len(result), 1)
        self.assertEqual((result[0].path, result[0].line), ("app.py", 5))
        body = render_comment(result, "completed")
        self.assertNotIn("[click]", body)
        self.assertNotIn("@user", body)
        self.assertNotIn("https://x.invalid", body)
        self.assertNotIn("`safe`", body)

    @patch("reviewbot.core.urllib.request.urlopen")
    def test_ai_rejects_oversized_additions_before_network(self, mocked):
        diff = "diff --git a/a.py b/a.py\n+++ b/a.py\n@@ -0,0 +1 @@\n+" + "x" * 7000
        with self.assertRaises(ValueError):
            ai_review(diff, "key")
        mocked.assert_not_called()

    @patch("reviewbot.core._http_json")
    def test_comment_marker_updates_only_bot_comment(self, request):
        request.side_effect = [
            [{"id": i, "user": {"login": "contributor", "type": "User"}, "body": MARKER if i == 8 else "ordinary"}
             for i in range(100)],
            [{"id": 42, "user": {"login": BOT_LOGIN}, "body": "old " + MARKER}],
            {},
        ]
        upsert_comment("https://api.example", "token", "org/repo", 7, "new")
        self.assertEqual(request.call_count, 3)
        self.assertEqual(request.call_args.args[0], "https://api.example/repos/org/repo/issues/comments/42")
        self.assertEqual(request.call_args.args[2], "PATCH")
        self.assertEqual(request.call_args_list[1].args[0], "https://api.example/repos/org/repo/issues/7/comments?per_page=100&page=2")

    @patch("reviewbot.core._http_json")
    def test_comment_marker_creates_when_none_exists(self, request):
        request.return_value = []
        upsert_comment("https://api.example", "token", "org/repo", 7, "new")
        self.assertEqual(request.call_args.args[2], "POST")

    @patch("reviewbot.core.urllib.request.urlopen")
    def test_http_helper_decodes_json_and_uses_expected_api_boundary(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'[{"id":1}]'
        result = _http_json("https://api.example/repos/org/repo/issues/7/comments", "token")
        self.assertEqual(result, [{"id": 1}])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.example/repos/org/repo/issues/7/comments")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer token")


if __name__ == "__main__":
    unittest.main()
