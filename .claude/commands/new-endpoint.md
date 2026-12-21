---
description: Checklist to build a new Practice 2 endpoint (service, route, tests, evidence, docs)
argument-hint: <what the endpoint must do>
---

Build this new endpoint in `practice2/`:

$ARGUMENTS

If the description above is empty, ask what the endpoint must do before writing code.
Follow the steps in order:

1. **Read the context.** Read `practice2/AI_CONTEXT.md` first, then `practice2/app/main.py`
   and the services related to the task. List the existing helpers you will reuse.
2. **Service.** Implement the logic in `practice2/services/` (one module per topic, no FastAPI
   imports). Run FFmpeg/ffprobe only through the `services/ffmpeg.py` wrappers. Add type hints,
   docstrings and clear comments, and cite any source copied from the internet.
3. **Route.** Add the endpoint in `practice2/app/`. Validate the options (422), turn
   `FFmpegError` into a 400, and clean up the temp folder on success and on error.
4. **Tests.** Write `practice2/tests/test_<topic>.py` with synthetic 1–2 second clips:
   - happy path: check the real output with ffprobe (codec, size, tracks...), not only the 200
   - errors: missing file, invalid option (422), file that is not a video (400)
5. **Verify.** Follow `.claude/commands/verify.md` and fix what fails. Never delete or weaken
   a test to make it pass.
6. **Evidence.** Call the endpoint for real and save the result (command + response or ffprobe
   output as `.txt`/`.json`, or a `.png` screenshot) in `practice2/evidence/`, with a name that
   starts with the exercise (e.g. `ex2_vp9_ffprobe.txt`). Never save video files there. If a
   screenshot has to be taken by hand, say which one.
7. **Docs.** Add a section to `practice2/PROMPTS.md` (prompt used, what the agent did, how it
   was verified, and "Our review and fixes" left for the team to fill in), and one line + a curl
   example to `practice2/README.md` (create it if it does not exist).

Do not modify `seminar2/`, `practice1/` or `first_seminar/`. Do not commit or push.
Finish with a short summary: files changed, test results and what is left for the team.
