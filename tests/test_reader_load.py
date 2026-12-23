"""Tests for reader_load.py. Each case is a hand-written sentence with a known answer.

Run: .venv/bin/python -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)

import reader_load  # noqa: E402


def counts(text, keep=()):
    report = reader_load.analyze(text, keep=set(keep))
    return report["counts"]


class ReducedRelative(unittest.TestCase):
    def test_object_relative_without_that(self):
        self.assertEqual(counts("This is the house the contractors built.")["reduced-relative"], 1)

    def test_object_relative_with_that_is_not_flagged(self):
        self.assertEqual(counts("This is the house that the contractors built.")["reduced-relative"], 0)

    def test_passive_relative_is_not_flagged(self):
        self.assertEqual(counts("This is the house that was built by the contractors.")["reduced-relative"], 0)

    def test_time_and_way_heads_are_not_flagged(self):
        self.assertEqual(counts("I remember the day we met.")["reduced-relative"], 0)

    def test_paper_coding_example(self):
        text = "Three fail on the old code, and the others check behaviour the old code never reached."
        self.assertEqual(counts(text)["reduced-relative"], 1)


class NounStack(unittest.TestCase):
    def test_five_noun_stack(self):
        self.assertEqual(counts("The test suite runtime regression fix landed yesterday.")["noun-stack"], 1)

    def test_two_nouns_are_not_a_stack(self):
        self.assertEqual(counts("The test suite passed.")["noun-stack"], 0)

    def test_proper_name_is_not_a_stack(self):
        self.assertEqual(counts("We use Google Cloud Platform daily.")["noun-stack"], 0)

    def test_keep_list_suppresses_known_term(self):
        text = "The fuel pump valve failed."
        self.assertEqual(counts(text)["noun-stack"], 1)
        self.assertEqual(counts(text, keep=["fuel pump valve"])["noun-stack"], 0)

    def test_keep_term_counts_as_one_noun_in_a_longer_stack(self):
        self.assertEqual(counts("The fuel pump valve failed.", keep=["fuel pump"])["noun-stack"], 0)
        text = "The fuel pump valve inspection schedule changed."
        self.assertEqual(counts(text, keep=["fuel pump"])["noun-stack"], 1)

    def test_keep_term_matches_whole_words_only(self):
        text = "The fuel pump valve failed."
        self.assertEqual(counts(text, keep=["pump val", "el pump"])["noun-stack"], 1)


class KeepFiles(unittest.TestCase):
    ROOT = os.path.dirname(HERE)

    def test_no_term_is_in_two_files(self):
        folder = os.path.join(self.ROOT, "keep-terms")
        paths = [reader_load.DEFAULT_KEEP] + [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                                              if n.endswith(".txt")]
        seen = {}
        for path in paths:
            for term in reader_load.read_keep([path]):
                self.assertNotIn(term, seen, f"{path} and {seen.get(term)}")
                seen[term] = path

    def test_subject_file_applies_only_when_named(self):
        text = "The webhook failed."
        general = reader_load.read_keep([reader_load.DEFAULT_KEEP])
        software = reader_load.read_keep([os.path.join(self.ROOT, "keep-terms", "software.txt")])
        self.assertEqual(counts(text, keep=general)["rare-word"], 1)
        self.assertEqual(counts(text, keep=general | software)["rare-word"], 0)


class AiPhrase(unittest.TestCase):
    def spans(self, text, keep=()):
        report = reader_load.analyze(text, keep=set(keep))
        return [f["span"].lower() for f in report["findings"] if f["feature"] == "ai-phrase"]

    def test_plain_phrase(self):
        self.assertEqual(self.spans("I hope this helps."), ["i hope this helps"])

    def test_alternatives_endings_and_gap(self):
        self.assertEqual(self.spans("It plays a truly central role here."), ["plays a truly central role"])
        self.assertEqual(self.spans("The report delves into costs."), ["delves"])

    def test_curly_apostrophe(self):
        self.assertEqual(self.spans("It isn\u2019t just a tool."), ["isn\u2019t just"])

    def test_whole_words_only(self):
        self.assertEqual(self.spans("The landscapers left."), [])

    def test_longer_phrase_hides_the_shorter_one(self):
        self.assertEqual(self.spans("It is a testament to the work."), ["a testament to"])

    def test_keep_term_is_not_flagged(self):
        self.assertEqual(self.spans("Set the page to landscape."), ["landscape"])
        self.assertEqual(self.spans("Set the page to landscape.", keep=["landscape"]), [])

    def test_fact_that_must_survive(self):
        self.assertEqual(self.spans("These facts must survive the rewrite."), ["must survive"])

    def test_every_line_has_a_type_and_is_unique(self):
        phrases = reader_load.load_phrases()
        self.assertTrue(all(kind for kind, _, _ in phrases))
        names = [name for _, name, _ in phrases]
        self.assertEqual(len(names), len(set(names)))


class ThingAsPerson(unittest.TestCase):
    def test_code_subject_swallows(self):
        self.assertEqual(counts("`is_file()` swallows that and returns False.")["thing-as-person"], 1)

    def test_config_wants(self):
        self.assertEqual(counts("The config wants a string.")["thing-as-person"], 1)

    def test_function_returns_is_not_flagged(self):
        self.assertEqual(counts("The function returns a list.")["thing-as-person"], 0)

    def test_people_subjects_are_not_flagged(self):
        self.assertEqual(counts("The users want a faster build.")["thing-as-person"], 0)
        self.assertEqual(counts("The team decided to wait.")["thing-as-person"], 0)

    def test_relative_pronoun_resolves_to_its_noun(self):
        self.assertEqual(counts("A function that swallows errors is dangerous.")["thing-as-person"], 1)


class NounAsVerb(unittest.TestCase):
    def test_calendar_it(self):
        self.assertEqual(counts("You should calendar it.")["noun-as-verb"], 1)

    def test_footnote_it(self):
        self.assertEqual(counts("You can footnote it.")["noun-as-verb"], 1)

    def test_ordinary_verbs_are_not_flagged(self):
        self.assertEqual(counts("Run the tests and check the output.")["noun-as-verb"], 0)

    def test_mistagged_adjective_is_not_flagged(self):
        # en_core_web_sm tags "verbose" here as a verb. WordNet knows it as an adjective.
        text = "There's obfuscating meaning by being needlessly verbose."
        self.assertEqual(counts(text)["noun-as-verb"], 0)

    def test_one_word_is_not_counted_twice(self):
        c = counts("We should timebox the spike.")
        self.assertEqual((c["noun-as-verb"], c["rare-word"]), (1, 0))


class RareWordAndCoinage(unittest.TestCase):
    def test_rare_word(self):
        self.assertEqual(counts("The perspicacity of the plan impressed everyone.")["rare-word"], 1)

    def test_common_words(self):
        self.assertEqual(counts("The plan impressed everyone.")["rare-word"], 0)

    def test_keep_list_suppresses_rare_word(self):
        text = "The perspicacity of the plan impressed everyone."
        self.assertEqual(counts(text, keep=["perspicacity"])["rare-word"], 0)
        self.assertEqual(counts(text, keep=["city"])["rare-word"], 1)

    def test_inline_code_is_ignored(self):
        self.assertEqual(counts("Call `idempotent_retry` twice.")["rare-word"], 0)

    def test_invented_hyphen_compound(self):
        self.assertEqual(counts("It is eating its own reader-patience budget.")["coinage"], 1)

    def test_common_hyphen_compound(self):
        self.assertEqual(counts("The end-to-end test passed.")["coinage"], 0)


class LongDependency(unittest.TestCase):
    def test_nested_relatives(self):
        text = ("The report that the team that the manager hired last spring wrote "
                "about the outage finally arrived.")
        self.assertGreaterEqual(counts(text)["long-dependency"], 1)

    def test_short_sentence(self):
        self.assertEqual(counts("The report arrived.")["long-dependency"], 0)

    def test_leading_label_is_not_the_subject(self):
        text = "**Root cause:** The retry wrapper hides timeout errors from the code that asked for the action."
        self.assertEqual(counts(text)["long-dependency"], 0)

    def test_definition_between_subject_and_verb(self):
        text = "The retry wrapper (the code that tries a failed action again) hides timeout errors."
        self.assertEqual(counts(text)["long-dependency"], 1)

    def test_if_clause_is_not_a_long_dependency(self):
        text = "If the scheduler puts a job in the queue again after a deploy, that job may run twice."
        self.assertEqual(counts(text)["long-dependency"], 0)


class Markdown(unittest.TestCase):
    def test_fenced_code_is_ignored(self):
        text = "Plain text here.\n\n```\nThe test suite runtime regression fix landed.\n```\n"
        self.assertEqual(sum(counts(text).values()), 0)

    def test_headings_are_checked_for_wording_only(self):
        self.assertEqual(sum(counts("# Test suite runtime regression fix\n\nThe build passed.\n").values()), 0)
        self.assertEqual(counts("## Words that the script cannot see\n")["thing-as-person"], 1)

    def test_table_cells_are_checked_for_wording_only(self):
        text = "| Step | Result |\n|---|---|\n| 1 | The config wants a string. |\n| 2 | test suite runtime fix |\n"
        c = counts(text)
        self.assertEqual(c["thing-as-person"], 1)
        self.assertEqual(c["noun-stack"], 0)
        lines = [f["line"] for f in reader_load.analyze(text, keep=set())["findings"]]
        self.assertEqual(lines, [3])

    def test_line_numbers_match_the_source(self):
        text = "First line is fine.\n\nThis is the house the contractors built.\n"
        report = reader_load.analyze(text, keep=set())
        lines = [f["line"] for f in report["findings"]]
        self.assertEqual(lines, [3])


class PaperExample(unittest.TestCase):
    def test_paper_intro_sentence_has_four_features(self):
        text = ("The convoluted sentence you are currently reading is quietly eating "
                "its own reader-patience budget.")
        c = counts(text)
        self.assertEqual(c["reduced-relative"], 1)
        self.assertEqual(c["thing-as-person"], 1)
        self.assertEqual(c["coinage"], 1)
        self.assertEqual(c["noun-stack"], 1)


class PlainText(unittest.TestCase):
    def test_plain_text_has_no_findings(self):
        text = ("The contractors built the house. Run the tests before you merge the branch. "
                "The users want a faster build.")
        self.assertEqual(sum(counts(text).values()), 0)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "reader_load.py"), *args],
                              capture_output=True, text=True)

    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                        dir=HERE)
        f.write(text)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_compare_better_exits_zero(self):
        before = self.write("The test suite runtime regression fix landed yesterday.\n")
        after = self.write("The fix for the slow test suite landed yesterday.\n")
        r = self.run_cli("--compare", before, after)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESULT: BETTER", r.stdout)
        self.assertIn(f"model: {reader_load.DEFAULT_MODEL}", r.stdout)

    def test_compare_worse_exits_one(self):
        before = self.write("The fix for the slow test suite landed yesterday.\n")
        after = self.write("The test suite runtime regression fix landed yesterday.\n")
        r = self.run_cli("--compare", before, after)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("RESULT: WORSE", r.stdout)

    def test_json_output(self):
        path = self.write("This is the house the contractors built.\n")
        r = self.run_cli("--json", path)
        data = json.loads(r.stdout)
        self.assertEqual(data["counts"]["reduced-relative"], 1)


if __name__ == "__main__":
    unittest.main()
