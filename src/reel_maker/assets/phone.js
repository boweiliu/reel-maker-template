// The recorder keeps the script visible while filming on a phone or desktop. ?reel=<id> is a real reel;
// ?example=1 shows the Deck List example.
const params = new URLSearchParams(location.search);
const EXAMPLE = params.has("example");
const reelId = params.get("reel") || "";
const EXAMPLE_LINES = [
  "Putting one card in three categories on Archidekt? That's a lot of clicking.",
  "So I asked Studio to build me my own.",
  "First: copy all of Scryfall. Every card, every tag.",
  "Then: a place to write down card names, with autocomplete. That's it.",
  "Search is instant. Even the pictures pop right in.",
  "And tagging? I just drag a card toward a category.",
  "Search, add, tag. All on one screen.",
  "Ninety-nine cards. Zero menus.",
];
const EXAMPLE_CAPTION = "Archidekt made me click through menus to tag every card, so I asked Studio to build me my own deck builder. 99 cards, zero menus. Made with Studio.";

const $ = (id) => document.getElementById(id);
const escapeHtml = (text) => String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fileUrl = (name) => `/api/reels/${encodeURIComponent(reelId)}/files/${name}`;
let reel = null;
let shownReelVersion = null;
let uploading = false;
let takesShown = null;
let scriptShown = null;
let camera = null;
let recorder = null;
let cameraState = "off";
let retryFile = null;
const cameraUnavailable = !window.isSecureContext
  ? "Recording needs a secure page. Use the shared link in your browser, or upload a video."
  : window.top !== window.self
    ? "Open the recorder in its own browser tab to use the camera."
    : !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder !== "function"
      ? "This browser can't record here. Open the link in your regular browser, or upload a video."
      : "";

function renderScript(lines) {
  const signature = JSON.stringify(lines);
  if (signature === scriptShown) return;
  scriptShown = signature;
  $("prompter").innerHTML = lines.map((line, i) => `<p><span>${i + 1}</span>${escapeHtml(line)}</p>`).join("");
}

function renderTakes() {
  const takes = reel?.takes || [];
  const chosen = reel?.choice?.take || takes[takes.length - 1]?.name;
  // The page checks for news every few seconds; redrawing unchanged takes would reset a video being watched.
  const signature = JSON.stringify([takes.map((take) => take.name), chosen]);
  if (signature === takesShown) return;
  takesShown = signature;
  $("phone-takes").hidden = takes.length === 0;
  $("take-list").innerHTML = takes.slice().reverse().map((take) => `
    <div class="phone-take ${take.name === chosen ? "chosen" : ""}">
      <video src="${fileUrl(`takes/${take.name}`)}" controls playsinline preload="metadata"></video>
      <div class="phone-take-row">
        <b>Take ${take.number}</b>
        <span class="sent">Sent to Studio</span>
        ${take.name === chosen ? '<em class="badge">Using this one</em>' : `<button class="ghost small" data-use="${escapeHtml(take.name)}">Use this take</button>`}
      </div>
    </div>`).join("");
  $("take-list").querySelectorAll("[data-use]").forEach((button) => button.addEventListener("click", async () => {
    const response = await fetch(`/api/reels/${encodeURIComponent(reelId)}/choose-take`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ take: button.dataset.use }),
    });
    if (response.ok) { reel = (await response.json()).reel; renderTakes(); }
  }));
}

function showReady(videoUrl, fileName, caption, filesUrl) {
  $("phone-ready").hidden = false;
  $("ready-video").src = videoUrl;
  renderShare($("phone-share"), { videoUrl, fileName, caption, filesUrl, sharePage: location.href });
}

function showMessage(text) {
  $("phone-message").hidden = !text;
  $("phone-message").textContent = text || "";
}

function showRecordStatus(text) {
  $("record-status").hidden = !text;
  $("record-status").textContent = text;
}

function updateRecorder() {
  $("record-text").textContent = {
    off: "Turn on camera", opening: "Opening camera…", ready: "Record take",
    recording: "Stop recording", stopping: "Saving recording…",
  }[cameraState];
  $("record-label").disabled = EXAMPLE || Boolean(cameraUnavailable) || uploading ||
    cameraState === "opening" || cameraState === "stopping";
  $("camera-cancel").hidden = cameraState !== "ready";
  $("upload-button").disabled = uploading || cameraState !== "off";
  $("retry-upload").hidden = !retryFile || uploading || cameraState !== "off";
}

function releaseCamera() {
  const active = recorder;
  recorder = null;
  if (active && active.state !== "inactive") active.stop();
  camera?.getTracks().forEach((track) => track.stop());
  camera = null;
  $("camera-preview").srcObject = null;
  $("camera-preview").hidden = true;
  cameraState = "off";
  updateRecorder();
}

async function openCamera() {
  showRecordStatus("");
  cameraState = "opening";
  updateRecorder();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: { facingMode: "user", width: { ideal: 720 }, height: { ideal: 1280 }, aspectRatio: { ideal: 9 / 16 } },
    });
    if (cameraState !== "opening") {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    camera = stream;
    for (const track of camera.getTracks()) {
      track.addEventListener("ended", () => {
        if (camera !== stream) return;
        releaseCamera();
        showRecordStatus("The camera or microphone disconnected. Try again or upload a video.");
      });
    }
    $("camera-preview").srcObject = camera;
    $("camera-preview").hidden = false;
    $("camera-preview").scrollIntoView({ block: "start" });
    cameraState = "ready";
    updateRecorder();
    $("record-label").focus({ preventScroll: true });
  } catch (error) {
    if (cameraState !== "opening") return;
    releaseCamera();
    showRecordStatus(error.name === "NotAllowedError"
      ? "Allow camera and microphone access in your browser, or upload a video."
      : "Couldn't open the camera and microphone. Check they're available, or upload a video.");
  }
}

function recordTake() {
  try {
    const mimeType = ["video/mp4", "video/webm;codecs=vp8,opus", "video/webm"]
      .find((type) => MediaRecorder.isTypeSupported(type));
    const active = new MediaRecorder(camera, { ...(mimeType && { mimeType }), videoBitsPerSecond: 2_500_000 });
    const chunks = [];
    active.ondataavailable = (event) => {
      if (event.data.size) chunks.push(event.data);
    };
    active.onerror = () => {
      if (recorder !== active) return;
      releaseCamera();
      showRecordStatus("Recording stopped unexpectedly. Try again or upload a video.");
    };
    active.onstop = () => {
      if (recorder !== active) return;
      const type = (chunks[0]?.type || active.mimeType).split(";")[0];
      releaseCamera();
      const take = new Blob(chunks, { type });
      if (take.size) upload(take);
      else showRecordStatus("No video was recorded. Try recording again.");
    };
    recorder = active;
    active.start();
    cameraState = "recording";
    showRecordStatus("Recording");
    $("prompter").scrollTop = 0;
    updateRecorder();
  } catch {
    releaseCamera();
    showRecordStatus("Couldn't start recording. Try again or upload a video.");
  }
}

$("record-label").addEventListener("click", () => {
  if (cameraState === "off") void openCamera();
  else if (cameraState === "ready") recordTake();
  else if (cameraState === "recording" && recorder?.state === "recording") {
    cameraState = "stopping";
    showRecordStatus("");
    updateRecorder();
    recorder.stop();
  }
});
$("camera-cancel").addEventListener("click", releaseCamera);
window.addEventListener("pagehide", releaseCamera);

// Send the original video straight to the reel, with progress and a retry if the connection drops.
function upload(file) {
  if (uploading) return;
  retryFile = null;
  uploading = true;
  updateRecorder();
  showRecordStatus("");
  $("upload-progress").hidden = false;
  $("upload-text").textContent = "Sending your take to Studio...";
  $("upload-bar").style.width = "0%";
  const request = new XMLHttpRequest();
  request.open("POST", `/api/reels/${encodeURIComponent(reelId)}/takes`);
  request.setRequestHeader("Content-Type", file.type && file.type.startsWith("video/") ? file.type : "video/mp4");
  request.upload.onprogress = (event) => {
    if (event.lengthComputable) $("upload-bar").style.width = `${Math.round((event.loaded / event.total) * 100)}%`;
  };
  const failed = () => {
    uploading = false;
    if (file.size) retryFile = file;
    $("upload-text").textContent = "Couldn't send that take.";
    updateRecorder();
  };
  request.onload = async () => {
    if (request.status !== 201) { failed(); return; }
    uploading = false;
    updateRecorder();
    $("upload-progress").hidden = true;
    showRecordStatus("Take sent to Studio.");
    if (await refresh()) $("phone-takes").scrollIntoView({ block: "start" });
  };
  request.onerror = failed;
  request.send(file);
}

$("upload-button").addEventListener("click", () => $("record-input").click());
$("retry-upload").addEventListener("click", () => { if (retryFile) upload(retryFile); });
$("record-input").addEventListener("change", (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  if (EXAMPLE) { showMessage("This is the example run, so takes aren't sent anywhere. Start your own reel to film one."); return; }
  upload(file);
});

async function refresh() {
  try {
    const response = await fetch(`/api/reels/${encodeURIComponent(reelId)}`);
    if (response.status === 404) {
      showMessage("This reel couldn't be found. Open the recorder again from Reel maker.");
      return false;
    }
    if (!response.ok) throw new Error("Couldn't load reel");
    reel = (await response.json()).reel;
  } catch {
    showMessage("Couldn't load this reel. Check your connection and open the link in the browser you signed in with.");
    return false;
  }
  if ($("record-controls").hidden) {
    $("record-controls").hidden = false;
    showRecordStatus(cameraUnavailable);
    updateRecorder();
  }
  $("phone-title").textContent = `${reel.request?.app?.display_name || "Your"} reel`;
  const lines = (reel.script?.lines || []).map((line) => line.say);
  renderScript(lines);
  showMessage(lines.length ? "" : "Studio hasn't written your script yet. Finish the steps on your computer first.");
  if (!uploading) renderTakes();
  const version = reel.state?.cuts || 1;
  // Only a finished cut: while Studio is editing, the file may be half written.
  const editing = reel.status?.stage === "edit" && reel.status?.state === "working";
  if (reel.has_reel_video && !editing && version !== shownReelVersion) {
    shownReelVersion = version;
    const slug = (reel.request?.app?.name || "my-app").replace(/[^a-z0-9-]/gi, "");
    showReady(`${fileUrl("reel.mp4")}?v=${version || 1}`, `${slug}-reel.mp4`, reel.reel?.caption || "", reel.video_file_url);
  }
  return true;
}

if (EXAMPLE) {
  // Example mode: the edit is done, so the phone shows the finished reel with its save and share buttons first.
  $("example-banner").hidden = false;
  $("phone-title").textContent = "Deck List reel";
  renderScript(EXAMPLE_LINES);
  showReady("/_media/deck-list-reel/deck-list-reel.mp4", "deck-list-reel.mp4", EXAMPLE_CAPTION);
} else if (!reelId) {
  showMessage("Open the recorder from Reel maker's Film your take screen.");
} else {
  refresh();
  // The reel shows up here when Studio finishes the edit, without reloading.
  setInterval(() => { if (!uploading) refresh(); }, 5000);
}
