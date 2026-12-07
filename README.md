<img src="assets/icon.svg" width="64" height="64" alt="">

# agent-workflow

The shared agent workflow for our projects, in one copy: skills, agent briefs and hooks. It runs in
T3 Code on one laptop, with Claude Code and Codex: [`install.sh`](install.sh) links it into the
folders both harnesses read, and every role starts on the model
[`agents/models.md`](agents/models.md) gives it. Each project keeps only
its own facts, in the files [`contract.md`](contract.md) lists, and its own project-only skills.

- How to change it: [`AGENTS.md`](AGENTS.md).
- How it is installed: clone it, then run [`install.sh`](install.sh) (`--check` reports drift). To
  update, run [`update.sh`](update.sh): it checks out the newest release tag and runs `install.sh`.
- Licensing of the parts derived from other work: [`NOTICE`](NOTICE).
