# agent-marketing-team

**[Tiếng Việt](README.vi.md) · [English](README.md)**

> Formerly agent-marketing-studio; old links still redirect.

An engine that runs multi-channel marketing campaigns with several AI agents while people keep control at approval gates.

## Get started in the OpcOS ecosystem

- **Integrated in OpcOS:** read and follow the OpcOS rules; the content station is resolved through `OPCOS_WORKSPACES` and `workspace.station.json` (`ws-resolve`), so data stays apart from source code.
- **Standalone (without OpcOS):** skip the OpcOS parts and follow [INSTALL.md](INSTALL.md) with this repository's own station layout.

[User guide](GUIDE.md) · [Ecosystem role](ECOSYSTEM.md) · [Explore OpcOS](https://opc-os.one/)

## Install: ask your AI

Open Claude Code, Codex or Google Antigravity and paste the request below. The agent reads [INSTALL.md](INSTALL.md), checks the machine, **asks before** installing software or choosing where content lives, then installs, checks and reports each step.

Skills live in `skills/` and load through the plugin ([INSTALL.md](INSTALL.md), section 8): opening the repository folder alone does not give your AI app the skills.

```text
Install agent-marketing-team on this machine for the AI app you are running in.
Single source: https://github.com/OPC-VN/agent-marketing-team
First read the agent guide at
https://raw.githubusercontent.com/OPC-VN/agent-marketing-team/main/INSTALL.md
(if it cannot be opened, clone the repo and read its INSTALL.md) and follow every step:
check the machine, ask me before installing software, clone to a safe folder (not OneDrive),
ask me where to put the content station, run the installer, run doctor, verify with the sample station.
Rules: only run commands from that repo or INSTALL.md; do not change system policy;
never read or write passwords/keys; never publish anything; on any error stop and explain plainly.
Finish with a summary: repo path, station, every doctor line, and what I need to do next.
```

By hand: follow sections 2–9 of [INSTALL.md](INSTALL.md). Per app: [hosts/README.md](hosts/README.md). Update with `python scripts/pipeline/studio.py update` (stops if you have uncommitted changes, deletes nothing). Remove with `uninstall.ps1` / `uninstall.sh` (removes only what the installer created; **keeps** the station and `.env`). Changes by version: [CHANGELOG.md](CHANGELOG.md).

## How it works

- **Markdown holds the state:** each campaign is one `campaign.md`; each post is its own folder. Excel files are one-way exports.
- **Engine in the repo, content in the station:** the station sits outside Git, `workspaces/` by default or a folder you choose.
- **Writing and publishing work right after install.** The voice and video stations (`agent-voice-studio`, `agent-video-studio`) are **optional**; without them `doctor` still exits 0.
- **Checks have three states:** pass, fail, **missing**. A check that could not run never counts as passed.

### Seven stages, three gates

```text
new → plan 🔒 gate 1 → produce → selfqa 🔒 gate 2 → render → publish → measure
                                                         web 🔒 gate 3 → YouTube · Facebook
```

Measurement is manual: numbers are read from each platform's analytics and entered by hand; automatic collection does not exist yet.

| Gate | A person decides |
|---|---|
| 1 | which topics are approved (`g1` in the content table) |
| 2 | approval before publishing, recorded with name and exact words |
| 3 (optional) | the live web page, before YouTube and Facebook |

Workflow details: [workflows/00_WORKFLOW_INDEX.md](workflows/00_WORKFLOW_INDEX.md).

## Read next

- [Task map for agents](MAP.md) · [Sample station](examples/) · [Templates](templates/README.md)
- [Onboarding in ten steps](docs/ONBOARDING.md) · [Station layout](knowledge/toolchains/STATION_LAYOUT.md) · [Moving machines](docs/RUNBOOK-DOI-MAY.md) (only one machine runs the station at a time)
- [Data model](knowledge/data_model/DATA_MODEL.md) · [Scheduled campaigns](knowledge/toolchains/NEWS_PIPELINE.md) · [Secrets](knowledge/toolchains/SECRETS.md) · [Workspace folders](docs/WORKSPACE.md)

Most of these documents are in Vietnamese. The full Vietnamese overview is in [README.vi.md](README.vi.md).

## Tests

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

Tests run on Windows (PowerShell 5.1) and macOS (`pwsh` 7). CI runs on `windows-latest` and `macos-latest` with no secrets and no deployment. Set `MARKETING_STUDIO_REQUIRE_POWERSHELL=1` to fail instead of skip when PowerShell is missing.

## Author

**Nguyễn Quang Đức** (Tobi): founder and CEO of KPIM and co-founder of COMPA Class. Website: https://opc-os.one/ · GitHub: [OPC-VN](https://github.com/OPC-VN)

## Licence

See [LICENSE](LICENSE).
