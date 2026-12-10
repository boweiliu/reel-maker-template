# Handing your work to Reel maker

The creator answers through the Reel maker app, not this chat. Each message names one stage and the reel folder. Do
that stage of the skill, write its file there, write `status.json` as `{"stage": "<stage>", "state": "done"}` (or
`"failed"` with an `"error"` sentence), and stop until the next message.

| Stage | Read | Write |
| --- | --- | --- |
| `research` | `request.json` | `interview.json` |
| `story` | `answers.json` | `tones.json` |
| `script` | `choice.json`, `change.json` if present | `script.json` |
| `footage` | `script.json` | `footage/*.mp4`, `footage.json` |
| `edit` | the take named in `choice.json`, `change.json` if present | `reel.mp4`, `reel.json` |

The creator records or uploads their take in Reel maker. For the edit, read the selected file under `takes/` using
the name in `choice.json`. Browser recordings can be MP4 or WebM, and a webcam recording can be landscape.

For Reel maker, the end card is about Imbue Studio. Keep the creator's app as the payoff before the card.
In the script, plan the final shot as an Imbue Studio card. For footage, use the bundled
`../brand/studio-end-card.mp4` (relative to this document) for the ending shot. During every edit or recut,
use that clip as the final shot. Replace the old app-branded card if the footage came from an earlier run.
This card carries the Studio mark, "Imbue Studio", and "Build personalized software".

On a recut, leave the current `reel.mp4` in place while you edit. Write the new cut to a temporary file,
check it, then replace `reel.mp4` when the cut is ready.

```
interview.json  {"questions": [{"q", "help", "guess", "quote"?}]}      quote: the creator's first prompt
tones.json      {"story", "tones": [{"key", "name", "hook", "recommended"?}],
                 "directions": [{"key", "name", "summary", "recommended"?}]}
script.json     {"lines": [{"say", "screen", "shot": "face|chat|prompt|app|end"}]}
footage.json    {"clips": [{"file", "caption"}], "privacy": [...]}
reel.json       {"caption", "checks": [...], "notes": [...]}
```
