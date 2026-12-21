---
description: Run the Practice 2 tests, check PEP8 and check that no video files are staged
---

Check the state of `practice2/`. Only report: do not fix, stage, unstage or commit anything.

Run the three checks even if one of them fails. If `pytest` or `flake8` is missing, run
`pip install -r practice2/requirements.txt` first.

1. **Tests.** Run the full suite. The files are split in two halves that run at the same time
   (faster than one run); together they cover every test file:

   ```bash
   cd "$(git rev-parse --show-toplevel)/practice2" || exit 1
   out=$(mktemp -d)
   python -m pytest -q -p no:cacheprovider $(ls tests/test_*.py | awk 'NR % 2 == 1') > "$out/a.txt" 2>&1 & a=$!
   python -m pytest -q -p no:cacheprovider $(ls tests/test_*.py | awk 'NR % 2 == 0') > "$out/b.txt" 2>&1 & b=$!
   wait $a; code_a=$?
   wait $b; code_b=$?
   tail -n 30 "$out/a.txt" "$out/b.txt"
   echo "exit codes: $code_a $code_b"
   ```

   The tests pass only if both exit codes are 0. Add up the counts of the two halves.

2. **PEP8** (settings in `practice2/.flake8`):

   ```bash
   cd "$(git rev-parse --show-toplevel)/practice2" && python -m flake8 app services tests
   ```

3. **No video files staged.** Any output from this command is a failure:

   ```bash
   cd "$(git rev-parse --show-toplevel)" && git diff --cached --name-only --diff-filter=d \
     | grep -iE '\.(mp4|m4v|mov|mkv|avi|webm|ts|m4s|ivf|obu|yuv|h26[45]|26[45]|hevc)$'
   ```

Finish with only this summary, plus one line per failure (test name or `file:line`, and why):

| Check | Status | Details |
|---|---|---|
| Tests | PASS / FAIL | N passed, N failed |
| PEP8 | PASS / FAIL | N problems |
| Staged videos | PASS / FAIL | none, or the file names |

**Overall: READY / NOT READY to commit**
