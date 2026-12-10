# Studio end card

`studio-end-card.mp4` is the two-second vertical clip used for new cuts. Its source is `studio-end-card.html`
and the Studio mark from the [Imbue Studio product page](https://imbue.com/product/studio).

From the workspace root, with the source under `.external_worktrees/reel-maker`, rebuild the clip with:

```bash
uv run --no-sync --with imageio-ffmpeg python .external_worktrees/reel-maker/tools/render_studio_end_card.py
```
