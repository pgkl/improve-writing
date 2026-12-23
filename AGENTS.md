# Instructions for agents

This folder is a writing skill. It has one main skill and four sub-skills.

- To improve a text, read `SKILL.md` and follow it. It tells you when to use each sub-skill. Full mode is the default. If Full mode fails, stop and report the error. Use Light mode only when the caller explicitly asks for it.
- To use one sub-skill, read its file:
  - `skills/unslop/SKILL.md`: cut AI patterns.
  - `skills/orwell-writing/SKILL.md`: improve word choice, cuts, voice and detail.
  - `skills/asd-ste100/SKILL.md`: rewrite text in Simplified Technical English.
  - `skills/rewrite-fidelity/SKILL.md`: check that a rewrite kept the meaning.
- Paths in a sub-skill are relative to the folder of that sub-skill.

If you change this folder:

- Run `.venv/bin/python scripts/reader_load.py --selftest` after a change to `scripts/`, `tests/` or a keep-terms file. If `.venv` does not exist, run `bash scripts/setup.sh --trf` first.
- When you change a package version, change `docker/requirements.txt` too. The image build runs the tests against those versions.
- Add or delete a keep term only when the user approves it.
- Keep each `LICENSE` file and the credits in `README.md`.
