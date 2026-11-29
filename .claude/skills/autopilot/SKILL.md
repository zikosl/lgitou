---
name: autopilot
description: Work alone through docs/autopilot/queue.md task by task, log progress, stop at STOP items, and survive usage limits (the run-autopilot.ps1 script restarts Claude one minute after the limit resets). Use with /autopilot or "كمّل وحدك".
---

# Autopilot

1. Read CLAUDE.md, docs/decisions/ (newest wins), docs/autopilot/log.md (last lines = where you stopped).
2. Take the first unchecked `[ ]` item in docs/autopilot/queue.md. Use the agents it names.
3. Do it fully: code + tests passing (`make test`). Small commits (`git commit`), never push, never secrets in git.
4. Tick it `[x]` and append to docs/autopilot/log.md: `YYYY-MM-DD HH:MM · NN · done · what changed · next`.
5. Go to the next item. Don't ask questions: take the most reasonable reading, write it in the log.
6. STOP items, or anything that spends money, buys, creates accounts, publishes, runs ads, or needs a legal filing: write `STOP NN · what Mounir must do` in the log, skip to the next item that doesn't depend on it.
7. Before context gets long, write a resume note in the log (current item, files touched, next step) so a fresh session continues.
8. When the queue is done or everything left is blocked: write `ALL DONE` or `BLOCKED` in the log and end.
