---
name: improve-writing
description: Use when the user asks to check or fix how hard a text is to read. The text can be an agent reply, a document, a status update or a prompt. It reads as dense or compressed, or it has strange words or AI tells. Covers noun stacks, a dropped "that", things that act like people ("the config wants") and nouns used as verbs ("timebox it"). Also covers rare words, invented compounds, filler, em dashes and AI vocabulary. Based on arXiv 2610.29162.
---

# Improve writing

LLM text often compresses the grammar instead of the content. It drops small words such as "that", stacks nouns, and gives things the verbs of people. A spaCy script counts these features. You rewrite the text for plain meaning with the whole document as context. You also apply the unslop patterns, and the STE rules in the mode that fits the reader. Then you check the rewrite, fix what fails and check it again. The checks are the script, ste-lint, an unslop scan, a naturalness read and the rewrite-fidelity check.

**Core rule: compress the content, not the grammar.**

## Input

- If the user gives a file path, check that file.
- If the user gives no file path, check your last reply in this conversation.

## Modes

| Mode | What you do | What it needs |
|---|---|---|
| Full | The rewrite, the scripts and your own checks | The Python environment in `.venv` |
| Light | The rewrite and your own checks. You do not run a script. | Nothing to install |

Full is the default. Use Light only when the caller explicitly asks for Light mode. The caller is the user, or the agent that gives you this task.

Never change from Full to Light yourself. If `.venv` does not exist, or a script stops with an error, Full fails. Then do this:

1. Stop. Do not give a rewrite, and do not change the input file.
2. Tell the caller that Full mode failed and that the checks are not complete. Give the error text.
3. Give the caller two options: fix the problem, or ask for Light mode explicitly. If `.venv` does not exist or a package is missing, the fix is the setup command (see "Commands").

A result such as `RESULT: WORSE` or `RESULT: FAIL` is not a script error. It is a finding about the rewrite, and "Procedure" tells you what to do.

An agent can ask for Light mode for its own task. That agent must tell its user that it used Light mode and that no script checked the text.

Do not run the setup command unless the user asks for it or approves it. It downloads up to 1.5 GB.

For Full, follow "Commands" and "Procedure". For Light, follow "Light mode". The other sections apply to both modes, except where they name a script.

## Light mode

1. If the input is a file, copy it to `~/.improve-writing/NAME-original.md`. Create that folder if it does not exist.
2. Read the whole document. Decide who the reader is and which STE mode fits that reader (see "Style rules"). Find the vague terms, and choose one name for each idea.
3. Read `references/fixes.md`, `references/ai-phrases.txt`, `skills/unslop/SKILL.md` and `skills/asd-ste100/SKILL.md`. If the STE mode is "none", you do not need the last file.
4. Read every paragraph, heading and table cell. Rewrite each one that is not plain. Find the features in `references/fixes.md` and the AI phrases yourself, and use the fix for each one. If a sentence is already clear, do not change it. Do not change a term from a keep-terms file that applies (see "Keep terms").
5. Check the rewrite. This is one round:
   - Do the claim check (Pass 2 in `skills/rewrite-fidelity/SKILL.md`) against the original.
   - Find each unslop pattern and AI phrase that is still in the rewrite.
   - If a person reads the text, do the naturalness read (see "Naturalness read").
6. Fix each place that fails, and do step 5 again. Stop after round 3.
7. If a claim is still lost or changed after round 3, and it is not under "Cut on purpose", keep the original.
8. If the input was a file, write the kept text to that file. If the input was your last reply, give the kept text in your reply.
9. Report in the light format (see "Report format"). Always include the first line of that format. Do not give a score, because no script measured the text.

## Commands

`SKILL_DIR` is the folder that contains this file. Replace `/path/to/improve-writing` with the full path of that folder. Some paths in this file start with `skills/`, `references/`, `scripts/` or `keep-terms/`. All of these paths are relative to that folder.

```bash
SKILL_DIR=/path/to/improve-writing
PY="$SKILL_DIR/.venv/bin/python"
RL="$SKILL_DIR/scripts/reader_load.py"
"$PY" "$RL" FILE                          # score one text
"$PY" "$RL" --compare ORIGINAL REWRITE    # exit 1 and "RESULT: WORSE" when a feature count goes up
python3 "$SKILL_DIR/skills/rewrite-fidelity/scripts/fidelity.py" ORIGINAL REWRITE
python3 "$SKILL_DIR/skills/asd-ste100/scripts/ste-lint.py" REWRITE
```

The setup command is `bash "$SKILL_DIR/scripts/setup.sh" --trf`.

Put all working files in `~/.improve-writing/`. Create that folder if it does not exist.

## AI phrases

`references/ai-phrases.txt` lists phrases that are common in AI text, sorted by type. In Full mode, the scoring script marks them as `ai-phrase`. In Light mode, read the file and find them yourself.

A match is a question, not a verdict. For each match, ask what the phrase tells the reader:

- If the phrase is the exact and literal term, keep it. For example, "landscape" is the exact term for a page layout.
- If a plainer phrase says the same thing, use the plainer phrase.
- If the phrase adds no fact, delete it. Write the deletion under "Cut on purpose".

The list is not complete, and AI wording changes with each new model. Also look for phrases that are not in the list but are of the same type. Check headings, table cells and captions too. One type to look for is drama about plain things. Examples are a fact that "must survive", a bug that "hides" and a script that "cannot see".

If you are not sure about a phrase, and you have a web search tool, search for that phrase together with "AI writing". Search only for the phrase. Never put the user's text, names or data in a search. If you have no search tool, use your own judgment.

Propose each new phrase in the report. Add it to the list only after the user approves it.

## Keep terms

A keep term is a term that the reader knows. The script does not flag it. There are three kinds of file:

| File | When it applies |
|---|---|
| `keep-terms.txt` | Always. The script loads it. |
| `keep-terms/SUBJECT.txt`, such as `keep-terms/software.txt` | When the user names the subject, or when the usual reader of the text works in that field |
| `.improve-writing/keep-terms.txt` in the root folder of the user's project | When the file exists and the text belongs to that project |

Add `--keep FILE` to the score command and to the compare command for each subject file and project file that applies. You can use `--keep` more than once. Use the same files in every round. If you are not sure that the reader knows the field, do not use the subject file.

## Procedure

1. Copy the text to `~/.improve-writing/NAME-original.md`.
2. Read the whole document. In `NAME-notes.md`, write the reader, the STE mode for that reader (see "Style rules") and the keep-terms files that apply (see "Keep terms"). Also write the vague terms, one name for each idea, and the terms that the reader knows.
3. Score the original with those keep-terms files.
4. Read every paragraph, heading and table cell. Rewrite each one that is not plain, and use the whole document as context. Do not look only at the flagged sentences. If a sentence is already clear, do not change it. For each finding, use the fix in `references/fixes.md`. Apply the unslop patterns and the STE rules for the mode.
5. Save the rewrite as `NAME-rewrite.md`.
6. Run the compare command, the fidelity script, the claim check (Pass 2 in `skills/rewrite-fidelity/SKILL.md`) and ste-lint. Run ste-lint only when the mode is Strict or STE-flavored. Then read the rewrite again and find each unslop pattern and AI phrase that is still in it. If a person reads the text, also do the naturalness read (see "Naturalness read"). Each run of step 6 is one round.
7. Fix each place that fails, and go to step 6. Stop after round 3. A place fails when:
   - the compare command prints WORSE
   - the fidelity script prints FAIL, unless the only cause is text under "Cut on purpose". If so, write the cause in the report. Do not change other sentences to make the script pass.
   - the claim check finds a lost or added claim that is not under "Cut on purpose"
   - ste-lint finds a hard violation
   - an unslop pattern is still in the rewrite and is not under "Kept on purpose"
   - the naturalness read finds a stiff, choppy, vague or repetitive place
8. Keep the rewrite that passes fidelity and has the lowest total. A rewrite passes fidelity when the fidelity script does not print FAIL, or when text under "Cut on purpose" is the only cause. If two rewrites have the same total, keep the later one. If no rewrite passes fidelity, keep the original.
9. If the input was a file, write the kept text to that file. If the input was your last reply, give the kept text in your reply.
10. Report in the format below.

## Rules for the rewrite

- Change a sentence only when the new text is plainer or clearer for the reader. A different word that means the same thing is not an improvement.
- When the original can mean two things, keep both meanings open if you can. If you must choose one, write the place under "Please check".
- Put a definition in its own sentence, or after the verb. Never put a definition between a subject and its verb.
- Do not add a new thing-as-person. Check the verbs in each definition that you add.
- Add only the words that the grammar needs. Do not add a claim, an example or a qualifier.
- Keep each number, name, condition and hedge from the original.
- Keep each technical term, or replace it with a phrase that means the same thing. "Merge", "deploy" and "release" are different events. The fidelity script does not catch this change.

## Style rules

Before you rewrite the text, read these two files:

- `skills/unslop/SKILL.md`: patterns of AI writing. Apply them to every text.
- `skills/asd-ste100/SKILL.md`: Simplified Technical English (STE). Apply it in the mode for the reader of the text.

| Who reads the text | STE mode | ste-lint |
|---|---|---|
| An agent or a program: a prompt, a system message, a tool description, an error message | Strict: all STE rules | run |
| A person: an agent reply, a status update, notes, or a document with no style guide of its own | STE-flavored: structural rules in full, lexical rules as advice | run |
| A person, and the document has its own style guide or repository convention | none: use the style guide | do not run |
| A person, and the text is creative, marketing or persuasive copy | none | do not run |

Use these rules when the skills give different instructions:

1. The meaning of the original comes first. This includes each claim, number, condition, hedge and prohibition.
2. Where a style guide differs from STE or unslop, use the style guide.
3. Some unslop rules tell you to add a source, a number, a plan or a mechanism (rules 3, 5, 25, 27 and 30). If the document gives that fact, use it. If the document does not give it, delete the phrase. If the deletion changes a claim or a hedge, keep the phrase and write it under "Kept on purpose". Never write a fact that the document does not give.
4. You can delete a sentence or a phrase that tells the reader nothing about the subject. Examples are a greeting, a preamble, praise, an offer of more help and a general conclusion (unslop rules 20, 22 and 25). Write each deletion under "Cut on purpose". If a sentence has a fact, number, condition, hedge or instruction about the subject, keep that item.

## Naturalness read

This read comes from step 7 of the editing procedure in `skills/orwell-writing/SKILL.md`. Do it only when a person reads the text. Do not do it in Strict mode.

1. Read the whole rewrite again, as its reader.
2. Find each place where an edit made the text stiff, choppy, vague or repetitive. Examples are a row of very short sentences, or the same subject at the start of each sentence.
3. Fix that place. The new text must pass every check of the mode. In STE-flavored mode, a sentence that you join has 25 words at most.

## Candidates

The script marks five features as candidates: thing-as-person, noun-as-verb, rare-word, coinage and ai-phrase. For each candidate, fix it or keep it. Keep it only when the reader of this text uses the term in the same way. Propose new keep terms in the report. For each one, name the type of file for it: general, subject or project. Add a term only after the user approves it. Delete a term only when the user asks.

## Report format

For Full:

```
mode: Full. Model: <model that the scoring script names>
score: TOTAL_BEFORE -> TOTAL_AFTER findings (WORDS_BEFORE -> WORDS_AFTER words), ROUNDS rounds
compare: <RESULT line>
fidelity: <RESULT line>. Claim check: N claims, M missing
STE mode: Strict | STE-flavored | none (<reason>)
ste-lint: N hard violations | not run
unslop: N instances in the original, M left (<rule numbers of the instances left>)
naturalness: N places changed | not run (Strict mode)
Kept on purpose: <feature or rule> "<span>": <reason>    (one line each, or "none")
Cut on purpose: "<sentence or phrase>": unslop rule N or ai-phrase    (one line each, or "none")
Please check: "<original text>": <the meaning that you chose>    (one line each, or "none")
Proposed AI phrases: <phrase> (<type>) | none
Keep-terms files: general, <subject and project files>
Proposed keep terms: <term> (<file>) | none
```

For Light:

```
mode: Light, because the caller asked for it. No script checked this text. ROUNDS rounds
Claim check: N claims, M missing
STE mode: Strict | STE-flavored | none (<reason>)
unslop: N instances in the original, M left (<rule numbers of the instances left>)
naturalness: N places changed | not run (Strict mode)
Kept on purpose: <feature or rule> "<span>": <reason>    (one line each, or "none")
Cut on purpose: "<sentence or phrase>": unslop rule N or ai-phrase    (one line each, or "none")
Please check: "<original text>": <the meaning that you chose>    (one line each, or "none")
Proposed AI phrases: <phrase> (<type>) | none
```

## Limits

- The score is a proxy. A lower score does not prove that people read the text faster. The user's blind read is the real test.
- In headings and table cells, the script checks only thing-as-person, noun-as-verb and ai-phrase.
- The script finds only the AI phrases in its list.
- The script does not find a rare pair of common words ("patience budget"), a vague word or a dropped article. Step 2 must find these.
- No script checks the unslop patterns or the naturalness of the text. The unslop scan and the naturalness read are your own judgment.
- In Light mode, no script checks your work. You can miss a feature or a change in meaning that a script finds.
- The default model is `en_core_web_trf` when it is installed. It uses about 2.6 GB of RAM for a few seconds. Set `READER_LOAD_MODEL=en_core_web_sm` to use 0.4 GB, with more parse errors.
