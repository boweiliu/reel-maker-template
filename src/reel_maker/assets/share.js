// The device share sheet can carry a file. Site links only open the next page for a manual upload.
const PLATFORMS = [
  { name: "TikTok", upload: "https://www.tiktok.com/upload" },
  { name: "Instagram", upload: "https://www.instagram.com/" },
  { name: "YouTube Studio", upload: "https://studio.youtube.com/" },
  { name: "X", upload: "https://x.com/compose/post" },
  { name: "LinkedIn", upload: "https://www.linkedin.com/feed/" },
];

function openStandaloneTab(url) {
  // Studio routes app links back into a frame. Its browser contract leaves a user-initiated blank tab to the browser.
  const tab = window.open("", "_blank");
  if (!tab) return false;
  tab.opener = null;
  tab.location.replace(url);
  return true;
}

function renderShare(root, { videoUrl, fileName, caption, filesUrl, sharePage }) {
  root.innerHTML = `
    <div class="share-main ${filesUrl ? "has-file" : ""}">
      <a class="primary" data-role="save" href="${videoUrl}" download="${fileName}">Save the video</a>
      <a class="primary" data-role="files" target="_blank" rel="noopener">Open in Files</a>
      <button class="primary dark" type="button" data-role="share" hidden>Prepare to share</button>
      <a class="ghost" data-role="share-browser" target="_blank" rel="noopener" hidden>Share in browser</a>
    </div>
    <div class="share-label">Caption</div>
    <div class="share-caption">
      <textarea aria-label="Caption" rows="3" data-role="caption"></textarea>
      <button class="ghost small" type="button" data-role="copy">Copy caption</button>
    </div>
    <p class="note share-status" data-role="status" role="status" hidden></p>
    <div class="share-label">Upload manually</div>
    <p class="note">Save the MP4, then attach it and paste the caption on the site.</p>
    <div class="share-platforms">
      ${PLATFORMS.map((p) => `<a class="platform" aria-label="Open ${p.name}" href="${p.upload}" target="_blank" rel="noopener noreferrer">${p.name}</a>`).join("")}
    </div>`;

  const q = (role) => root.querySelector(`[data-role="${role}"]`);
  if (filesUrl) q("files").href = filesUrl;
  const draft = q("caption");
  const message = q("status");
  const share = q("share");
  draft.value = caption;
  const status = (text) => { message.hidden = !text; message.textContent = text; };
  const canShareFile = (file) => Boolean(navigator.share && navigator.canShare?.({ files: [file] }));
  let file = null;

  share.hidden = !canShareFile(new File([new Uint8Array([0])], "probe.mp4", { type: "video/mp4" }));
  if (share.hidden && sharePage && window.top !== window.self) {
    const link = q("share-browser");
    link.href = sharePage;
    link.hidden = false;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      if (!openStandaloneTab(link.href)) status("Your browser blocked the new tab. Save the video and upload it instead.");
    });
  }

  share.addEventListener("click", async () => {
    share.disabled = true;
    try {
      if (file) {
        // A fresh click opens the share sheet even when fetching the video took a long time.
        await navigator.share({ files: [file], text: draft.value });
        status("Video handed to your device. Check the caption in the app you chose.");
        return;
      }
      status("Getting the video ready…");
      const response = await fetch(videoUrl);
      if (!response.ok || response.headers.get("Content-Type")?.split(";")[0] !== "video/mp4") {
        throw new Error("Video download failed");
      }
      const blob = await response.blob();
      if (!blob.size) throw new Error("Video download was empty");
      const prepared = new File([blob], fileName, { type: "video/mp4" });
      if (!canShareFile(prepared)) {
        status("This device can’t share this video. Save it and upload it instead.");
        return;
      }
      file = prepared;
      share.textContent = "Share video";
      status("Video ready. Choose an app to share it with. Some apps need you to paste the caption.");
    } catch (error) {
      status(error.name === "AbortError" ? "" : file
        ? "Couldn’t open sharing. Save the video and upload it instead."
        : "Couldn’t get the video. Try again, or save it and upload it instead.");
    } finally {
      share.disabled = false;
    }
  });
  q("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(draft.value);
      status("Caption copied.");
    } catch {
      draft.focus();
      draft.select();
      status("Copy the selected caption.");
    }
  });
}
