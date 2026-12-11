#!/usr/bin/env python3
"""Controls for scripts/register_next.py, the register's identity allocator.

The numbers here are far past any the register will reach, so the
identities they make name no real row.
"""
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import register_next  # noqa: E402
from temporary_git import environment  # noqa: E402

#  A row's identity, written so that this file spells none.
ROW = "SR-%d"
#  An item no roadmap has, spelled so that this file names none.
ASKER = "R%d.%d" % (0, 10)
TEXT = "---\nstatus: open\n---\n\nA row.\n\nCompletion: x\n"


def git(root, *arguments):
    subprocess.run(["git", *arguments], cwd=root, check=True,
                   env=environment(), stdout=subprocess.DEVNULL)


class Allocate(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.root = Path(self.scratch.name)
        self.rows = self.root / register_next.DIRECTORY
        self.rows.mkdir(parents=True)
        git(self.root, "init", "-q")

    def tearDown(self):
        self.scratch.cleanup()

    def write(self, number):
        (self.rows / ("SR-%d.md" % number)).write_text(TEXT)

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "x")

    def test_an_empty_register_starts_after_the_second_roadmap(self):
        self.assertEqual(register_next.allocate(self.root, 2),
                         ["SR-%d" % (register_next.SECOND_ROADMAP_LAST + n)
                          for n in (1, 2)])

    def test_the_highest_file_decides(self):
        self.write(90000)
        self.write(90007)
        self.assertEqual(register_next.allocate(self.root, 1), [ROW % 90008])

    def test_a_deleted_row_keeps_its_number(self):
        #  A retired row has no file, and its number is not taken again.
        self.write(90000)
        self.write(90009)
        self.commit()
        (self.rows / (ROW % 90009 + ".md")).unlink()
        self.commit()
        self.assertEqual(register_next.allocate(self.root, 1), [ROW % 90010])

    def test_another_local_branch_counts(self):
        self.commit()
        git(self.root, "checkout", "-q", "-b", "other")
        self.write(90020)
        self.commit()
        git(self.root, "checkout", "-q", "-")
        self.assertFalse((self.rows / (ROW % 90020 + ".md")).exists())
        self.assertEqual(register_next.allocate(self.root, 1), [ROW % 90021])

    def test_file_writes_rows_check_py_refuses_until_filled(self):
        self.write(90030)
        out = io.StringIO()
        with redirect_stdout(out):
            register_next.main(["2", "--file", "--root", str(self.root)])
        self.assertEqual(out.getvalue().split(),
                         ["roadmap/register/%s.md" % (ROW % n)
                          for n in (90031, 90032)])
        text = (self.rows / (ROW % 90031 + ".md")).read_text()
        self.assertTrue(text.startswith("---\nkind: TODO\n"))
        import check
        fields, body, problems = check.register_row(text)
        self.assertEqual(problems, [])
        self.assertFalse(check.REGISTER_VALUES["kind"].fullmatch(
            fields["kind"][1]))

    def test_questions_are_numbered_from_one_and_apart_from_rows(self):
        question = "Q-%d"
        self.write(90050)
        directory = self.root / register_next.QUESTION_DIRECTORY
        self.assertEqual(register_next.allocate(self.root, 1, True),
                         [question % 1])
        directory.mkdir(parents=True)
        (directory / (question % 4 + ".md")).write_text("# x\n")
        self.commit()
        (directory / (question % 4 + ".md")).unlink()
        self.commit()
        #  A question's number is never taken again either.
        self.assertEqual(register_next.allocate(self.root, 2, True),
                         [question % 5, question % 6])
        self.assertEqual(register_next.allocate(self.root, 1), [ROW % 90051])

    def test_a_question_file_check_py_refuses_until_filled(self):
        out = io.StringIO()
        with redirect_stdout(out):
            register_next.main(["--question", "--file", "--asked-by",
                                ASKER, "--root", str(self.root)])
        name = "Q-%d.md" % 1
        self.assertEqual(out.getvalue().split(),
                         ["roadmap/questions/" + name])
        text = (self.root / register_next.QUESTION_DIRECTORY
                / name).read_text()
        self.assertIn("Asked by %s on " % ASKER, text)
        import check
        parts = check.question_parts(text)
        for label in check.QUESTION_PARTS:
            self.assertIn(label, parts)
        self.assertIn("TODO", parts["Default until answered"][1])

    def test_outside_a_repository_the_files_alone_count(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        (root / register_next.DIRECTORY).mkdir(parents=True)
        (root / register_next.DIRECTORY
         / (ROW % 90040 + ".md")).write_text(TEXT)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(register_next.allocate(root, 1), [ROW % 90041])


class Decisions(unittest.TestCase):
    def test_past_spec_and_every_reserved_block(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        (root / "spec.md").write_text("D90010 and D90012 decided.\n")
        own, others = [], [(90013, 90020)]
        original = register_next.blocks
        register_next.blocks = lambda *a, **k: (own, others)
        self.addCleanup(setattr, register_next, "blocks", original)
        self.assertEqual(register_next.allocate(root, 2, decision=True),
                         ["D90021", "D90022"])
        #  A running item's own block first, past what spec.md took.
        own.append((90011, 90012))
        self.assertEqual(register_next.allocate(root, 2, decision=True),
                         ["D90011", "D90021"])


class DecisionsOnBranches(unittest.TestCase):
    """The collisions of 2026-11-25 and 26: a number another branch
    holds, or one handed out and not yet committed, is not given again."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        git(self.root, "init", "-q", "-b", "main")
        (self.root / "spec.md").write_text("D90010 decided.\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "x")
        original = register_next.blocks
        register_next.blocks = lambda *a, **k: ([], [])
        self.addCleanup(setattr, register_next, "blocks", original)

    def test_a_number_another_branch_holds_is_skipped(self):
        git(self.root, "checkout", "-q", "-b", "other")
        (self.root / "spec.md").write_text("D90010 and D90030 decided.\n")
        git(self.root, "commit", "-q", "-am", "y")
        git(self.root, "checkout", "-q", "main")
        self.assertEqual(register_next.allocate(self.root, 1, decision=True),
                         ["D90031"])

    def test_a_number_handed_out_is_claimed_until_it_is_old(self):
        with redirect_stdout(io.StringIO()) as out:
            register_next.main(["--decision", "2", "--root", str(self.root)])
        self.assertEqual(out.getvalue().split(), ["D90011", "D90012"])
        self.assertEqual(register_next.allocate(self.root, 1, decision=True),
                         ["D90013"])
        path = register_next.claims_path(self.root)
        self.assertEqual(path.name, register_next.CLAIMS)
        import datetime
        later = (datetime.date.today()
                 + datetime.timedelta(days=register_next.CLAIM_DAYS + 1))
        self.assertEqual(register_next.claims(self.root, today=later), {})


class RowsInWorktrees(unittest.TestCase):
    """Two worktrees of one clone, an item's streams, filed rows side by
    side and were given the same number."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        top = Path(self.scratch.name)
        self.root = top / "clone"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        (self.root / register_next.DIRECTORY).mkdir(parents=True)
        (self.root / register_next.DIRECTORY
         / (ROW % 90040 + ".md")).write_text(TEXT)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "x")
        self.other = top / "stream"
        git(self.root, "worktree", "add", "-q", "-b", "stream",
            str(self.other))
        original = register_next.blocks
        register_next.blocks = lambda *a, **k: ([], [])
        self.addCleanup(setattr, register_next, "blocks", original)

    def test_a_filed_number_is_not_given_in_another_worktree(self):
        with redirect_stdout(io.StringIO()):
            register_next.main(["--file", "--root", str(self.root)])
        self.assertTrue((self.root / register_next.DIRECTORY
                         / (ROW % 90041 + ".md")).exists())
        self.assertEqual(register_next.allocate(self.other, 1),
                         [ROW % 90042])
        #  A question's number is claimed apart from a row's.
        with redirect_stdout(io.StringIO()):
            register_next.main(["--question", "--file", "--asked-by", ASKER,
                                "--root", str(self.other)])
        self.assertEqual(register_next.allocate(self.root, 1, question=True),
                         ["Q-%d" % 2])
        #  A number only proposed, not filed, is not claimed.
        with redirect_stdout(io.StringIO()):
            register_next.main(["--root", str(self.other)])
        self.assertEqual(register_next.allocate(self.root, 1),
                         [ROW % 90042])

    def test_allocating_and_claiming_wait_for_the_identity_lock(self):
        """V6-09: two worktrees filing at once take turns, so the second
        allocates past the first's claim; a leftover temporary file of
        another writer is never this one's (V6-13)."""
        claims = register_next.claims_path(self.root, "SR")
        claims.parent.mkdir(parents=True, exist_ok=True)
        claims.with_suffix(".tmp").mkdir()
        command = [sys.executable, str(Path(register_next.__file__)), "--file",
                   "--root", str(self.other)]
        with register_next.identities_locked(self.root):
            waiting = subprocess.Popen(command, env=environment(),
                                       stdout=subprocess.PIPE, text=True)
            with self.assertRaises(subprocess.TimeoutExpired):
                waiting.wait(timeout=1.5)
            #  The holder files its row meanwhile.
            identities = register_next.given(type("Arguments", (), {
                "root": self.root, "count": 1, "question": False,
                "decision": False, "file": True})())
        out, _ = waiting.communicate(timeout=60)
        self.assertEqual(waiting.returncode, 0)
        self.assertEqual(identities, [ROW % 90041])
        self.assertIn(ROW % 90042, out)
        self.assertEqual(sorted(register_next.claims(self.root, kind="SR")),
                         [90041, 90042])

    def test_a_stream_branch_takes_its_items_block(self):
        class Items:
            @staticmethod
            def running_states(root):
                return [{"item": "a", "branch": "str"},
                        {"item": "b", "branch": "stream"}]
        git(self.other, "checkout", "-q", "-b", "stream-two")
        self.assertEqual(register_next.stream_item(Items, self.other), "b")
        self.assertIsNone(register_next.stream_item(Items, self.root))


class Delete(unittest.TestCase):
    def test_a_deleted_row_leaves_its_citations_quoted(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        rows = root / register_next.DIRECTORY
        rows.mkdir(parents=True)
        gone, kept, merged = ROW % 90050, ROW % 90051, ROW % 90052
        (rows / (gone + ".md")).write_text(TEXT + "\nMerged: %s.\n" % merged)
        (rows / (kept + ".md")).write_text(TEXT)
        (root / "ROADMAP.md").write_text(
            "Takes %s, %s and %s; `%s` already quoted; %s0 is another.\n"
            % (gone, kept, merged, gone, gone))
        changed = register_next.delete(root, [gone])
        self.assertEqual(changed, [register_next.DIRECTORY + "/%s.md" % gone,
                                   "ROADMAP.md"])
        self.assertFalse((rows / (gone + ".md")).exists())
        self.assertEqual(
            (root / "ROADMAP.md").read_text(),
            "Takes `%s`, %s and `%s`; `%s` already quoted; %s0 is another.\n"
            % (gone, kept, merged, gone, gone))
        with self.assertRaises(SystemExit):
            register_next.delete(root, [gone])

    def test_a_span_wrapped_onto_the_next_line_is_left_as_it_is(self):
        gone = ROW % 90050
        text = ("a `wrapped\nspan`; `%s`'s gone and %s too.\n\n"
                "`not closed\n\n%s\n" % (gone, gone, gone))
        self.assertEqual(register_next.quote_citations(text, {gone}),
                         "a `wrapped\nspan`; `%s`'s gone and `%s` too.\n\n"
                         "`not closed\n\n`%s`\n" % (gone, gone, gone))


if __name__ == "__main__":
    unittest.main()
