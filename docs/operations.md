# Operations

- **Restart after a code change:** `python3 .external_worktrees/reel-maker/deploy/install.py` (it restarts the program
  when the entry is unchanged), or `uv run --no-sync system/scripts/workspace_scripts/verify_app.py reel-maker --restart
  --marker "Make a reel" --refresh` to restart and refresh open windows.
- **Logs:** `/var/log/supervisor/reel-maker-stderr.log` (requests, errors, content-policy blocks).
- **Data:** real reels live under `data/.apps/reel-maker/` (`REEL_MAKER_DATA_DIR` overrides it).
- **Background work:** the app keeps running after the window closes so it can watch the reel chats.

## Stalled reels

The app checks every reel with a step in progress every 30 seconds (`src/reel_maker/watchdog.py`), from outside the
chat: the chat app's view of the chat, when it or the reel folder last changed, free memory, and the memory guard's
record of what it stopped. It does this with no window open (`stop_when_no_windows = false`).

| What it sees | What it does |
| --- | --- |
| The chat's turn ended, or it reported a failure, with the step not done, for 2 minutes | Sends the same step again (a stopped chat is started by the send), up to 3 times |
| Under 700 MB free when it would repair | Waits up to 10 minutes for memory, then repairs anyway |
| The chat mid-turn but silent for 15 minutes | Says so on the waiting screen |
| ... for 30 minutes | Stops the chat and sends the step again |
| 3 repairs used up, or the chat deleted | Stops; the waiting screen offers "Try again" and the link to the chat |

Everything it notices and does goes to the reel's `health.json` and shows on the waiting screen.

## Time estimates

The waiting screen uses the median of up to 10 recent completed runs of the same kind on this workspace. The app
records the start and the agent's completion time in each reel's `timing.json`. The estimate describes the usual
total time for that stage.

Before this workspace has finished a stage once, a starting estimate stands in: `DEFAULT_STAGE_SECONDS` in
`src/reel_maker/reels.py`, which the app sends with each stage's timing and the page carries its own copy of
(`DEFAULT_STAGE_SECONDS` in `assets/wizard.js`, for a reel recorded before the app sent it). Those numbers are on
the generous side on purpose: a first step that runs past its estimate reads as broken, one that finishes early
reads as a pleasant surprise. The first measured run replaces the starting estimate, and the example run shows the
starting estimate too, so a first-time viewer sees what a first run will be told.

The screen says which of the two it is showing, because only one of them is evidence: a measured estimate reads
"About 1 min for this step, from 2 past runs" with those runs listed under "Past runs", and a starting estimate
reads "About 6 min for this step, a starting estimate, not this workspace's own timing yet". Past its usual time,
a measured stage says "Still working. Past runs took about 1 min." and an unmeasured one says "Still working. No
timing from this workspace yet; about 6 min is the starting estimate." The starting numbers are changed by
measured runs, not by guesswork: `research`, `story` and `script` match runs in the workspace that first used
this app, and `footage`, `edit` and their change requests are still starting estimates with no runs behind them.

## When something looks wrong

| What you see | Cause and fix |
| --- | --- |
| Phone shows "Starting up..." forever, the app works on the computer | The workspace's sharing router is sending the visit somewhere else. Check the app's registered address matches the port it listens on (`grep -A2 'name = "reel-maker"' data/.state/apps.toml`), and look for leftover routers: `ps -o pid,ppid,lstart,args -C caddy,frpc`. Any caddy or frpc with parent pid 1 is a leftover from a sharing-service crash; stop it. This is a known Studio bug (reported to Imbue 2026-11-11 and 2026-11-17). |
| Videos on the footage or reel screens are blank | `curl -s -o /dev/null -w "%{http_code}" localhost:8100/_media/deck-list-reel/deck-list-reel.mp4` should be 200; otherwise `examples/` is missing from the clone. |
| No QR code, or it points at `localhost` | The workspace is not shared, so there is no address a phone can open. Turn sharing on. |
| Share button missing on a computer | Expected: only devices that can share a video file (mostly phones) show it. The platform buttons save the video, copy the caption and open the upload page instead. |
