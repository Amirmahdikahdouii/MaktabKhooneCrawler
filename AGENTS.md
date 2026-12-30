## Agent skills

### Remotion rendering

Run Remotion CLI commands from `motion/` so `remotion.config.ts` uses the shared Chrome Headless Shell under `~/.local/share/remotion/chrome-headless-shell/`. For Node API renders, pass `~/.local/share/remotion/chrome-headless-shell/chrome-headless-shell-linux64/chrome-headless-shell` as `browserExecutable` after expanding `~`.

Use `npm run render:all` for the dashboard reel and README GIF. Run renders sequentially because Rspack shares a single cache lock.

### Issue tracker

Issues live in GitHub Issues for `Amirmahdikahdouii/MaktabKhooneCrawler` via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical triage labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
