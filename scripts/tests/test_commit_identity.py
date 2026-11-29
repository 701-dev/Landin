"""scripts/commit_identity.py refuses what is not the maintainer's."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_identity  # noqa: E402
from temporary_git import environment  # noqa: E402

ME, OUTSIDE, OTHER = "me@example.invalid", "guest@example.invalid", "work@example.invalid"


class CommitIdentity(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name)
        self.git("init", "-q", "-b", "main")

    def git(self, *arguments, author=ME, committer=ME):
        subprocess.run(("git",) + arguments, cwd=self.repository, check=True,
                       capture_output=True,
                       env=environment(GIT_AUTHOR_EMAIL=author,
                                       GIT_COMMITTER_EMAIL=committer))

    def commit(self, message="x", **who):
        self.git("commit", "-q", "--allow-empty", "-m", message, **who)

    def findings(self, *revisions):
        return commit_identity.findings(self.repository,
                                        list(revisions) or ["HEAD"],
                                        {ME}, {OUTSIDE})

    def test_the_maintainers_commits_pass(self):
        self.commit()
        self.commit("applied", author=OUTSIDE)
        self.commit("with\n\nCo-authored-by: G <%s>" % OUTSIDE.upper())
        self.git("tag", "-a", "-m", "t", "v1")
        self.assertEqual(self.findings(), [])

    def test_another_author_is_refused(self):
        self.commit(author=OTHER)
        self.assertEqual(len(self.findings()), 1)
        self.assertIn("author <%s>" % OTHER, self.findings()[0])

    def test_another_committer_is_refused(self):
        self.commit(committer=OTHER)
        self.assertIn("committer <%s>" % OTHER, self.findings()[0])

    def test_an_outside_contributor_does_not_commit(self):
        self.commit(author=OUTSIDE, committer=OUTSIDE)
        self.assertEqual(len(self.findings()), 1)

    def test_an_assistant_co_author_is_refused(self):
        self.commit("x\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
        self.commit("y\n\n  co-authored-by: nobody")
        self.assertEqual(len(self.findings()), 2)

    def test_another_tagger_is_refused(self):
        self.commit()
        self.git("tag", "-a", "-m", "t", "v1", committer=OTHER)
        self.git("tag", "light")
        self.assertEqual(self.findings(), ["tag v1: tagger <%s>" % OTHER])

    def test_a_range_leaves_older_commits_out(self):
        self.commit(author=OTHER)
        self.commit()
        self.assertEqual(self.findings("HEAD~1..HEAD"), [])

    def test_the_file_names_a_maintainer(self):
        maintainer, outside = commit_identity.identities()
        self.assertTrue(maintainer)
        self.assertFalse(maintainer & outside)


if __name__ == "__main__":
    unittest.main()
