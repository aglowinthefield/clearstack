# ClearStack

Agent skills for run records, CI watching, stats, reflection and memory review, plus a local dashboard. Standard-library Python only.

- Run the tests with `python3 -m unittest discover -s tests`.
- The repo has no CI. Once the tests pass, commit, fast-forward `main` and push.
- Agents load skills from an install clone, not from this checkout. After you push, run `agent-skills-sync` if it is on `PATH`, so the installed skills update.
