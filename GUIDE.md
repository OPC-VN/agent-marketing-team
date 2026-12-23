# agent-marketing-team: user guide

**[Tiếng Việt](GUIDE.vi.md) · [English](GUIDE.md)**

## When to use it

Planning and producing marketing content across blog, YouTube and Facebook, where you approve topics and publishing yourself.

## Start

1. Install by following [INSTALL.md](INSTALL.md) or paste the install prompt from the [README](README.md) into your AI app.
2. Run `doctor` and read each line.
3. Look at the filled sample in [examples/](examples/) before making your own channel.

## The usual flow

1. Tell the agent what the campaign is for and who reads it.
2. It proposes topics. **You approve** the ones you want (gate 1).
3. It writes each post for every channel and checks its own work.
4. **You approve** before anything is published (gate 2). With the optional gate 3 you also view the live web page first.
5. After publishing, the real link is recorded. Numbers are not collected automatically: you read them in each platform's analytics and enter them by hand, then they go into the campaign file.

## What you should know

- The agent never sets an approval on its own.
- Nothing is published during install.
- Voice and video are optional add-ons.
- Edits made in exported Excel files do not flow back.

## Folders created at install

The installer creates the content station: `workspaces/` in the repository by default, or a folder you choose. Inside: `CHANNELS.md`, `AUTHOR.md` and one folder per channel, each holding its campaigns and posts. The layout is described in [STATION_LAYOUT.md](knowledge/toolchains/STATION_LAYOUT.md). Uninstall keeps the station and `.env`.
