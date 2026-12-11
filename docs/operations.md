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

The screen says one thing either way: "About 1 min for this step", and past that time "Still working. Usually
takes about 1 min." Where the number came from is not the waiting person's problem, so the page never explains it.

Almost every run is a first run on its own workspace, so the starting numbers are the ones that matter most and
they come from measured runs, not guesswork:

| Stage | Starting estimate | Where it comes from |
| --- | --- | --- |
| `research` | 330s | the two reels that first ran this app (6.5 min, 4.4 min) |
| `story` | 75s | the same two reels (1.2 min, 1.3 min) |
| `script` | 90s | the same two reels (1.6 min, 1.4 min) |
| `footage` | 1200s | a first filming run on a workspace that installed the app (20.4 min); an earlier 8 min guess was 12 minutes short |
| `edit` | 800s | a first editing run on a workspace that installed the app (13.3 min); an earlier 10 min guess was 3 minutes short |
| `script-change`, `edit-change` | 120s, 240s | starting estimates |

Change a number when a measured run shows it is wrong, so the next workspace's first run starts closer.

## When something looks wrong

| What you see | Cause and fix |
| --- | --- |
| Phone shows "Starting up..." forever, the app works on the computer | The workspace's sharing router is sending the visit somewhere else. Check the app's registered address matches the port it listens on (`grep -A2 'name = "reel-maker"' data/.state/apps.toml`), and look for leftover routers: `ps -o pid,ppid,lstart,args -C caddy,frpc`. Any caddy or frpc with parent pid 1 is a leftover from a sharing-service crash; stop it. This is a known Studio bug (reported to Imbue 2026-11-11 and 2026-11-17). |
| Videos on the footage or reel screens are blank | `curl -s -o /dev/null -w "%{http_code}" localhost:8100/_media/deck-list-reel/deck-list-reel.mp4` should be 200; otherwise `examples/` is missing from the clone. |
| No QR code, or it points at `localhost` | The workspace is not shared, so there is no address a phone can open. Turn sharing on. |
| Share button missing on a computer | Expected: only devices that can share a video file (mostly phones) show it. The platform buttons save the video, copy the caption and open the upload page instead. |
