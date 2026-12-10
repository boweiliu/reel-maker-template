# Reel maker

An Imbue Studio template. To install it on a workspace, ask your agent: "Install Reel maker from
https://github.com/boweiliu/reel-maker-template" (it follows `skills/import-reel-maker/SKILL.md`). MIT licensed; the
`make-app-reel` skill in `skills/` is Lauren's, shipped unchanged.

A Studio app that walks you through making a short vertical reel (Reels / TikTok / Shorts) about an app you built in
Studio. It is the app around Lauren's `make-app-reel` skill (shipped unchanged in `skills/make-app-reel/`): you answer
the interview as a survey, see the script play as a storyboard, film your take on your phone or webcam, and get
the finished reel with save and share buttons.

**Status: working.** Picking an app starts a Studio chat for the reel (the reel agent), which follows Lauren's skill,
read from the copy in `skills/make-app-reel/` and left unchanged. The app adds only a short agreement on where to put
the work (`docs/agent-contract.md`, about 30 lines). The app watches each chat and repairs a stall itself
(`src/reel_maker/watchdog.py`). Run end to end with a real chat on 2026-11-17 on the Deck List app.

## What you can try

- **Example run** (`/?example=1`, or "See an example run first" on the welcome screen): the whole flow filled in with
  the Deck List reel. Every step in the list can be clicked to jump straight to it. Nothing is saved.
- **The walkthrough** (`/`): seven steps (pick your app, answer questions, pick a tone, see your script, check the
  footage, film your take, watch your reel), with a waiting screen whenever Studio is working.
- **Your reels:** reopen any run from the welcome screen. Reviewing earlier screens keeps the saved cut available.
  The example links back to your current reel, and interview drafts survive that round trip in the same browser tab.
- **The recorder** (`/phone`, reached from "Record on this device" or the QR code): read the script beside your camera
  preview, record in the browser or upload an existing video, then play back your takes and choose one for the edit.
  Camera and microphone access require a supported browser and a secure page. On a phone, open the link in your
  regular browser and keep using that browser to reuse your workspace sign-in.
- **Finished reels:** inside Studio, use **Open in Files** and download the video there. New cuts end with the
  bundled Imbue Studio card in `brand/`.
- **Sharing:** when the device supports file sharing, prepare the share, then select **Share video** to hand the
  MP4 and caption to its [share sheet](https://www.w3.org/TR/web-share/). The receiving app decides whether to
  use the caption. The site links are for manual upload and don't send the video or post anything.

## How it works

One Flask server (`src/reel_maker/runner.py`) serves two pages and their scripts:

| Part | Where |
| --- | --- |
| Server: pages, QR codes, example videos, the app's public address, the reel API | `src/reel_maker/runner.py` |
| Reels on disk and their Studio chats | `src/reel_maker/reels.py`, `docs/agent-contract.md` |
| Noticing a stalled chat, telling the creator, repairing it | `src/reel_maker/watchdog.py` |
| Walkthrough (computer and phone layouts) | `src/reel_maker/assets/wizard.html`, `wizard.js` |
| Recorder: script, camera and takes | `src/reel_maker/assets/phone.html`, `phone.js` |
| Save and share the finished reel | `src/reel_maker/assets/share.js` |
| Styles | `src/reel_maker/assets/style.css` |
| Example run's videos | `examples/deck-list-reel/` |
| Lauren's reel instructions (what the real version will run) | `skills/make-app-reel/` |
| Install on a workspace | `deploy/install.py`, `workspace/supervisord/reel-maker.conf` |

The QR code points at the app's address on the workspace's shared domain, which the server asks the workspace shell
for (`/api/inventory`), so a phone signed in to the workspace can open it. The QR code is shown only when the app
has a shared address.

## Install, run, test

From the workspace root, with this repo cloned at `.external_worktrees/reel-maker`:

```bash
python3 .external_worktrees/reel-maker/deploy/install.py      # install or update, start, check /health
```

Tests (from the repo folder):

```bash
uv run --no-sync --project . pytest -q src test_reel_maker_ratchets.py
```

More in `docs/`: `setup.md`, `operations.md`, `design.md`, `tests.md`.
