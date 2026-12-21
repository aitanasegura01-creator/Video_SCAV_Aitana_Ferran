/** GUI: send a video to POST /jobs, follow its progress and play the result. */

const POLL_INTERVAL = 500;  // ms between two questions to GET /jobs/{job_id}
const MAX_POLL_ERRORS = 10;  // failed questions in a row before giving up

const $ = (id) => document.getElementById(id);
const video = $("video");
const hlsPlayer = createHlsPlayer({
  video, quality: $("quality"), playing: $("playing"), stats: $("stats"),
  error: $("player-error"),
});
let selectedFile = null;
let running = false;

/** The API returns URLs that start with "/". Without it they also work behind a proxy. */
const relative = (url) => url.replace(/^\//, "");
const megabytes = (bytes) => `${(bytes / 1e6).toFixed(2)} MB`;
const selected = (name) => document.querySelector(`input[name="${name}"]:checked`).value;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/* ---- Form ---- */

function updateForm() {
  $("codecs").hidden = selected("action") !== "convert";
  $("start").disabled = running || !selectedFile;
  $("start").textContent = running ? "Working..." : "Start";
}

function selectFile(file) {
  if (!file) return;
  selectedFile = file;
  $("file-name").textContent = file.name;
  $("file-size").textContent = megabytes(file.size);
  updateForm();
}

$("file").addEventListener("change", (event) => selectFile(event.target.files[0]));
$("job-form").addEventListener("change", updateForm);

// Without preventDefault() in both events, the browser would open the dropped file
$("dropzone").addEventListener("dragover", (event) => {
  event.preventDefault();
  $("dropzone").classList.add("dragging");
});
$("dropzone").addEventListener("dragleave", () => $("dropzone").classList.remove("dragging"));
$("dropzone").addEventListener("drop", (event) => {
  event.preventDefault();
  $("dropzone").classList.remove("dragging");
  selectFile(event.dataTransfer.files[0]);
});

/* ---- Job ---- */

/** Show the state of the job. Without a percentage the bar moves without a value. */
function showProgress(step, percent) {
  $("step").textContent = step;
  $("percent").textContent = percent === undefined ? "" : `${Math.floor(percent)}%`;
  if (percent === undefined) $("progress").removeAttribute("value");
  else $("progress").value = percent;
}

/** Return the JSON of a response, or throw an error with the message of the API. */
async function readResponse(response) {
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data;
  // In the automatic 422 errors of FastAPI, detail is a list
  const detail = Array.isArray(data?.detail)
    ? data.detail.map((item) => item.msg).join(", ") : data?.detail;
  const error = new Error(detail || `The server answered with an error (${response.status}).`);
  error.status = response.status;
  throw error;
}

/** Ask for the job every 500 ms until it ends, and return its result. */
async function followJob(jobId) {
  let errors = 0;
  while (true) {
    let job = null;
    try {
      job = await readResponse(await fetch(`jobs/${jobId}`, { cache: "no-store" }));
      errors = 0;
    } catch (error) {
      if (error.status === 404) throw new Error("The job was lost: the server was restarted.");
      // A short network problem does not stop the job in the server
      errors += 1;
      if (errors >= MAX_POLL_ERRORS) throw new Error("The connection with the server was lost.");
    }
    if (job) {
      showProgress(job.current_step, job.progress);
      if (job.status === "completed") return job.result;
      if (job.status === "failed") throw new Error(job.error);
    }
    await wait(POLL_INTERVAL);
  }
}

$("job-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (running || !selectedFile) return;

  const action = selected("action");
  const body = new FormData();
  body.append("video", selectedFile);
  body.append("action", action);
  if (action === "convert") body.append("codec", selected("codec"));

  running = true;
  updateForm();
  clearOutput();
  $("empty").hidden = true;
  $("job").hidden = false;
  $("job-error").textContent = "";
  showProgress("Uploading the video");
  try {
    const job = await readResponse(await fetch("jobs", { method: "POST", body }));
    const result = await followJob(job.job_id);
    if (action === "hls") showStream(result);
    else showFiles(result.renditions);
  } catch (error) {
    if (!$("progress").hasAttribute("value")) $("progress").value = 0;  // stop the animation
    $("step").textContent = "Failed";
    $("job-error").textContent = error.message;
  } finally {
    running = false;
    updateForm();
  }
});

/* ---- Player ---- */

/** Remove the previous result, so its video does not keep playing during the next job. */
function clearOutput() {
  hlsPlayer.reset();
  video.removeAttribute("src");
  video.load();
  $("output").hidden = true;
}

function showOutput(isStream) {
  $("output").hidden = false;
  $("file-controls").hidden = isStream;
  $("hls-controls").hidden = !isStream;
}

function showStream(stream) {
  showOutput(true);
  const masterUrl = relative(stream.master_url);
  // Not stream.player_url: its src starts with "/", which is wrong behind some proxies
  $("player-link").href = `player?src=${encodeURIComponent(masterUrl)}`;
  hlsPlayer.load(masterUrl);
}

/** Convert has one file. The ladder has one per rendition, from best to worst quality. */
function showFiles(renditions) {
  showOutput(false);
  $("renditions").replaceChildren(...renditions.map((rendition) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = rendition.name;
    button.addEventListener("click", () => playFile(rendition, button));
    return button;
  }));
  $("renditions").hidden = renditions.length === 1;
  playFile(renditions[0], $("renditions").firstChild);
}

/** Play a file from the current position, so the renditions can be compared. */
function playFile(rendition, button) {
  const position = video.currentTime;
  const wasPaused = video.hasAttribute("src") && video.paused;
  for (const other of $("renditions").children) {
    other.setAttribute("aria-pressed", String(other === button));
  }
  $("player-error").textContent = "";
  $("file-info").textContent =
    `${rendition.file} | ${rendition.width}x${rendition.height} | ` +
    megabytes(rendition.size_bytes) +
    (rendition.target_bitrate_kbps ? ` | target ${rendition.target_bitrate_kbps} kbit/s` : "");
  $("download").href = relative(rendition.url);
  $("download").download = rendition.file;

  video.src = relative(rendition.url);
  video.currentTime = position;  // applied when the new file is loaded
  if (!wasPaused) video.play().catch(() => {});  // if autoplay is blocked, the user presses play
}

function showUnsupported() {
  $("player-error").textContent =
    "This browser cannot play this file (H.265 is the least supported codec). " +
    "The conversion is correct: download it to watch it in another player.";
}

// Only for the files: hls.js handles its own errors, and there the video has no src attribute
// of ours. An unknown video codec can also give no error, only the audio with a size of 0.
const isFile = () => video.hasAttribute("src") && !$("file-controls").hidden;
video.addEventListener("error", () => {
  if (!isFile()) return;
  if (video.error?.code === MediaError.MEDIA_ERR_NETWORK) {
    $("player-error").textContent = "The video could not be downloaded from the server.";
  } else {
    showUnsupported();
  }
});
video.addEventListener("loadedmetadata", () => {
  if (isFile() && !video.videoWidth) showUnsupported();
});

updateForm();
