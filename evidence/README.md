# Codex evidence pack
Submission requires lifecycle stages, capabilities and models used. This is a template, not evidence of completed work. Link actual sanitized prompts, outputs, commits, PRs, CI runs, screenshots and release. Do not publish secrets or raw private transcripts.
| Stage | Evidence to collect |
|---|---|
| Understand | Problem analysis and scope decision |
| Plan | Milestone plan and architecture decision |
| Build | Actual prompts, diffs, commits |
| Test | Commands, test results and CI links |
| Review | Codex review findings, fixes, PR links |
| Document | README and architecture changes |
| Ship | Release tag, runnable instructions, verified URL |
| Automate | GitHub Actions run and regression gate |
Use LOG.md for dated entries. Record actual model and effort shown in Codex, not guessed values. Link this directory in submission after it is populated and public.

## Day 1 collected evidence

- `LOG.md`: actual Understand, Plan, Build, Test and self-review work, limitations and implementation commit.
- `day-01-checks.txt`: sanitized excerpts from actual Docker/backend/browser command outputs.
- `day-01-clean-start.txt`: clean committed-source startup and smoke-check result.
- `screenshots/day-01-{desktop,mobile}-{overview,response,loading,error,empty}.png`: actual Playwright screenshots at 1440px and 390px widths. Overview/response use the real local API; loading/error/empty are deliberately induced browser-test states.

No public PR, GitHub Actions run, release or hosted deployment is claimed by these local artifacts.
