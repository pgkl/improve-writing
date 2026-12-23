# Improve writing

This skill makes AI writing easier to read. It rewrites a text and checks the rewrite, for up to 3 rounds. It works with any AI agent that can read files and run shell commands.

`SKILL.md` is the main skill. It uses four sub-skills in `skills/`:

| Sub-skill | What it does |
|---|---|
| `unslop` | Cuts patterns of AI writing, such as AI vocabulary, filler and em dashes. |
| `orwell-writing` | Guides word choice, what to cut, voice and detail in plain English. |
| `asd-ste100` | Rewrites text in Simplified Technical English. |
| `rewrite-fidelity` | Checks that a rewrite kept the meaning of the original. |

## Modes

| Mode | What it does | Set up |
|---|---|---|
| Full (default) | The agent rewrites the text and checks it with the sub-skills. Three scripts also score the text, lint it and check the meaning. | Python and a language model |
| Light | The agent does the same work without the scripts. | None |

Full is the default. If Full cannot run, it stops and gives the error. It never changes to Light by itself. You can then fix the problem or ask for Light mode.

Light is quicker to start, but the agent checks its own work. A Light report always says that no script checked the text. Full gives you a score and checks that do not depend on the agent.

## Set up Full mode

You do not need this step for Light mode.

Install [uv](https://docs.astral.sh/uv/). Then run this command in this folder:

```bash
bash scripts/setup.sh --trf
```

The command creates a Python environment in `.venv` and installs a small and a large language model. The large model adds about 1.5 GB to the download. If you do not want it, leave out `--trf`. The scoring script then uses the small model, which makes more mistakes when it reads the grammar of a sentence. If you have both models, set `READER_LOAD_MODEL=en_core_web_sm` to use the small model.

If a download fails, run the command again.

## Use

If your agent loads skills from a folder, put this whole folder there. If it does not, tell the agent to read `SKILL.md` and follow it. Then ask:

> Use improve-writing on path/to/file.md

For Light mode, ask:

> Use improve-writing in light mode on path/to/file.md

If you do not give a path, the agent checks its last reply. To use only one sub-skill, tell the agent to read the `SKILL.md` file of that sub-skill.

## Keep terms

A keep term is a term that your readers know. The scoring script does not flag it. The terms are in text files, with one term per line:

| File | Contents | When it applies |
|---|---|---|
| `keep-terms.txt` | General terms, such as "credit card payment" | Always |
| `keep-terms/software.txt` | Software, AI and data terms | When you or the agent choose it |
| `keep-terms/product-design.txt` | Product and design terms | When you or the agent choose it |
| `keep-terms/health.txt` | Health terms, as an example | When you or the agent choose it |
| `.improve-writing/keep-terms.txt` in your own project | The terms of that project | When the text belongs to that project |

These files are starter sets. Add and delete terms to fit your readers. For a new subject, add a text file to `keep-terms/`.

After each run, the agent proposes new terms and names the file for each one. It adds a term only after you approve it.

To run the scoring script yourself with extra files of keep terms, use `--keep` once for each file:

```bash
.venv/bin/python scripts/reader_load.py --keep keep-terms/software.txt FILE
```

> **Disclaimer:** The author of `keep-terms/health.txt` has no health background, and no health professional reviewed this list of terms. It is here only as an example of how keep terms can be used for a specific subject.

## AI phrases

`references/ai-phrases.txt` lists 164 phrases that are common in AI text, such as "plays a pivotal role" and "here's the thing". The scoring script marks each match, also in headings and tables.

A match does not mean that the phrase is wrong. The agent keeps a phrase when it is the exact term, and changes it when plainer words say the same thing. The agent also looks for similar phrases that are not in the list, and proposes them in its report. It adds a phrase only after you approve it.

AI wording changes with each new model, so the list needs regular updates.

## Check pull requests

The container image `ghcr.io/pgkl/improve-writing` holds the skill, Python, both language models and the command `writing-check`. The command scores the prose files that a pull request adds or changes. To use it, add this workflow to your project:

```yaml
name: writing
on: pull_request
permissions:
  contents: read
jobs:
  writing:
    runs-on: ubuntu-latest
    container: ghcr.io/pgkl/improve-writing:latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      - run: |
          git config --global --add safe.directory "$GITHUB_WORKSPACE"
          writing-check --base ${{ github.event.pull_request.base.sha }} --out "$GITHUB_STEP_SUMMARY"
```

The check is advice. It gives a warning for each file that has more findings of any type than before, but it does not fail the job. A longer text often has more findings, so a warning does not prove that the text is worse. The job fails only when the check itself fails.

The command reads `*.md`, `*.mdx` and `*.txt` files. To check other files, list them in `.improve-writing/files` in your project, with one glob on each line. The command also uses the keep terms of your project. It does not read text inside code, such as a button label.

The image has a tag for each published commit, and `latest` is the newest one. It is built for `linux/amd64` only.

## Sources and credits

Other people wrote the four sub-skills. They come from public repositories, under the MIT license. Each folder has the `LICENSE` file of its author.

| Sub-skill | Source | Author | This copy |
|---|---|---|---|
| `unslop` | [pstack](https://github.com/cursor/plugins/tree/main/pstack) | Lauren Tan | October 2026 version, new description and settings in `SKILL.md` |
| `orwell-writing` | [agent-skills](https://github.com/robertdevore/agent-skills) | Robert DeVore | new description in `SKILL.md` |
| `asd-ste100` | [asd-ste100-skill](https://github.com/danyuchn/asd-ste100-skill) | Dustin Yuchen Teng | new description in `SKILL.md`, no upstream README |
| `rewrite-fidelity` | [rewrite-fidelity-skill](https://github.com/meiluosi/rewrite-fidelity-skill) | fengyu | no upstream README or GitHub workflow |

The scoring script is based on Clark, Martin and Mahowald (2026), "Why is AI-generated language so hard to understand?" ([arXiv 2610.29162](https://arxiv.org/abs/2610.29162)).

The list of AI phrases uses these sources. The list marks the phrases that have no source.

- Wikipedia, [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) (CC BY-SA 4.0)
- [tropes.fyi](https://tropes.fyi/tropes-md) by ossama.is (CC BY 4.0)
- [stop-slop](https://github.com/hardikpandya/stop-slop) by Hardik Pandya (MIT)
- [The load-bearing vocabulary of Claude](https://louisabraham.github.io/load-bearing/) by Louis Abraham (MIT)
- [AI Tells](https://graphite.io/research/ai-tells) by Druck, Paredes and Smith, Graphite
- [Current AI Tells](https://ehprybylski.substack.com/p/current-ai-tells) by E. Prybylski
- [Common AI words](https://www.grammarly.com/blog/ai/common-ai-words/) by Grammarly
- [Avoid AI slop](https://momenticmarketing.com/blog/avoid-ai-slop.md) by Tyler Einberger, Momentic
- [Words overused by AI](https://www.contentbeta.com/blog/list-of-words-overused-by-ai/) by Rishabh Pugalia, ContentBeta
- Articles about Claude's wording by [Johanna Larsson](https://jola.dev/posts/how-to-stop-claude-from-saying-load-bearing), [Werner Robitza](https://slhck.info/software/2026/06/22/claudish.html), [mcp.directory](https://mcp.directory/blog/stop-claude-inventing-jargon-2026) and [crystl](https://crystl.dev/blog/footgun-and-other-things-claude-says)

## License

This project uses the MIT license. See [LICENSE](LICENSE). The sub-skills stay under the copyright of their authors.
