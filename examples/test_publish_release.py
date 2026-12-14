import json
import subprocess
import unittest
from unittest.mock import patch

from scripts.publish_release import publish_release


TAG = "v1.0.0"
COMMIT = "a" * 40
ARCHIVE = f"ANCAD_Latex2CAD-manual-install-{TAG}.zip"


def response(stdout="", returncode=0):
    return subprocess.CompletedProcess(["gh"], returncode, stdout=stdout)


@patch("scripts.publish_release.subprocess.run")
class PublishReleaseTests(unittest.TestCase):
    def test_default_branch_publishes_first_release_at_built_commit(self, run):
        run.side_effect = [response(returncode=1), response(), response()]

        publish_release(TAG, COMMIT, "branch")

        command = run.call_args.args[0]
        self.assertEqual(command[:7], ["gh", "release", "create", TAG, ARCHIVE, "--target", COMMIT])
        self.assertTrue(run.call_args.kwargs["check"])

    def test_tag_push_uses_existing_tag(self, run):
        run.side_effect = [response(returncode=1), response()]

        publish_release(TAG, COMMIT, "tag")

        self.assertEqual(run.call_args.args[0][:6], ["gh", "release", "create", TAG, ARCHIVE, "--verify-tag"])

    def test_release_rerun_keeps_existing_asset(self, run):
        run.return_value = response(json.dumps({
            "isDraft": False,
            "assets": [{"name": ARCHIVE, "state": "uploaded"}],
        }))

        publish_release(TAG, COMMIT, "branch")

        self.assertEqual(run.call_count, 1)

    def test_release_without_archive_is_reported_as_incomplete(self, run):
        run.return_value = response(json.dumps({"isDraft": False, "assets": []}))

        with self.assertRaisesRegex(RuntimeError, "without the uploaded asset"):
            publish_release(TAG, COMMIT, "branch")

        self.assertEqual(run.call_count, 1)

    def test_existing_draft_requires_review(self, run):
        run.return_value = response(json.dumps({"isDraft": True, "assets": []}))

        with self.assertRaisesRegex(RuntimeError, "draft for v1.0.0 already exists"):
            publish_release(TAG, COMMIT, "branch")

        self.assertEqual(run.call_count, 1)

    def test_branch_can_publish_an_unreleased_tag_for_the_built_commit(self, run):
        run.side_effect = [response(returncode=1), response(f"refs/tags/{TAG}\n"), response(COMMIT), response()]

        publish_release(TAG, COMMIT, "branch")

        self.assertEqual(run.call_args.args[0][:6], ["gh", "release", "create", TAG, ARCHIVE, "--verify-tag"])

    def test_branch_refuses_unreleased_tag_for_a_different_commit(self, run):
        run.side_effect = [response(returncode=1), response(f"refs/tags/{TAG}\n"), response("b" * 40)]

        with self.assertRaisesRegex(RuntimeError, "this ZIP was built from"):
            publish_release(TAG, COMMIT, "branch")

        self.assertEqual(run.call_count, 3)
