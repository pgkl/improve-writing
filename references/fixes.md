# Fix rules for each feature

Core rule: compress the content, not the grammar. Delete repeats and filler, but keep every claim. Keep the small words that show how the words in a sentence connect: "that", "the", "of", "for" and a full verb.

A fix adds only the words that the grammar needs. A fix does not add a new claim, example, reason or qualifier. If a fix makes a sentence longer than 25 words, split the sentence.

## noun-stack

Name the main noun first. Connect the other nouns with "of", "for", "on" or "in", or with a clause that starts with "that".

| Before | After |
|---|---|
| the ops dashboard error panel | the error panel on the operations dashboard |
| the test suite runtime regression fix | the fix for the slower test suite |

Keep the stack when it is a fixed name that the reader knows ("fuel pump valve"). Propose that name as a keep term.

## reduced-relative

Put "that" back. If the clause is long, make it a separate sentence.

| Before | After |
|---|---|
| the three tests the old path never hit | the three tests that the old code path never ran |
| the spec the API docs promise | the specification that the API documentation gives |

## long-dependency

Put the subject next to its verb. Move a long modifier after the verb or into its own sentence.

| Before | After |
|---|---|
| The report that the team that the manager hired last spring wrote about the outage finally arrived. | The manager hired a team last spring. That team wrote a report about the outage. The report finally arrived. |

## thing-as-person (candidate)

Use the literal verb: say what the thing does.

| Before | After |
|---|---|
| the retry wrapper swallows the timeout | the retry wrapper catches the timeout error and discards it |
| the config wants a string | the config setting takes a string |
| facts that must survive the rewrite | facts that the rewrite must keep |
| the edge case the migration script trips on | the unusual case that the migration script does not handle |

Keep the phrase when it is a normal term for the reader. For engineers, "the function expects an integer" is normal. For a client manager, it is not.

## noun-as-verb (candidate)

Use a common verb.

| Before | After |
|---|---|
| land the patch | merge the patch |
| timebox the investigation to two days | limit the investigation to two days |
| surface the count on the dashboard | show the count on the dashboard |
| gate each retry on a deadline check | allow each retry only before the deadline |

## rare-word (candidate)

Use the common word. If the reader needs the term, define it the first time that you use it.

Keep the word when the reader uses it every day. Propose it as a keep term.

## coinage (candidate)

Replace the invented compound with a plain phrase.

| Before | After |
|---|---|
| its own reader-patience budget | how much patience the reader still has |
| the double-run count | the number of jobs that ran twice |

## ai-phrase (candidate)

Say the plain fact. If the phrase adds no fact, delete it. Keep the phrase when it is the exact and literal term.

| Before | After |
|---|---|
| The cache plays a pivotal role in performance. | The cache makes the page load faster. (Only when the document says so.) |
| It is not just a tool, it is a platform. | It is a platform. |
| This check does the heavy lifting. | This check finds most of the errors. (Only when the document says so.) |

## Problems that the script does not find

- a rare pair of common words ("patience budget")
- a vague word ("the work between systems")
- a dropped article ("Fix landed")

Find these problems when you read the whole document in step 2.
