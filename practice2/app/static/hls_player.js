/**
 * HLS player with a quality selector and a label with the rendition being played.
 * Used by the player page (/player) and by the GUI (/). It needs hls.js.
 *
 * The argument has the elements of the page: video, quality (<select>), playing (label), stats,
 * error and, optionally, log (<ol> with the history of changes).
 */
function createHlsPlayer({ video, quality, playing, stats, error, log }) {
  const AUTO = -1;  // the value that hls.js uses for the automatic quality
  let hls = null;

  const levelName = (level) => `${level.height}p`;

  /** Stop and start again with an empty player, also after loading another stream. */
  function reset() {
    if (hls) hls.destroy();
    hls = null;
    quality.replaceChildren(new Option("Auto", AUTO));
    quality.disabled = true;
    playing.textContent = "-";
    stats.textContent = "";
    error.textContent = "";
    if (log) log.replaceChildren();
  }

  function load(url) {
    reset();
    if (!window.Hls) {
      error.textContent = "hls.js could not be downloaded from the CDN.";
      return;
    }
    if (!Hls.isSupported()) {
      error.textContent = "This browser does not support hls.js (Media Source Extensions).";
      return;
    }
    hls = new Hls({
      // Short buffers: with the default 30 s a short clip is downloaded at once, and the
      // automatic quality could not react to a change of the network speed.
      maxBufferLength: 8,
      maxMaxBufferLength: 8,
      backBufferLength: 0,
      // Shorter averages of the measured speed (default: 3 and 9). A short clip has few segments
      // to measure, and with the default values Auto needs several loops to go up again.
      abrEwmaFastVoD: 1,
      abrEwmaSlowVoD: 3,
    });

    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      hls.levels
        .map((level, index) => ({ level, index }))
        .sort((a, b) => b.level.height - a.level.height)
        .forEach(({ level, index }) => quality.add(new Option(levelName(level), index)));
      quality.disabled = false;
      video.play().catch(() => {});  // if autoplay is blocked, the user presses play
    });

    // Sent when a segment of another rendition reaches the screen, not when it is requested or
    // downloaded, so the label shows what is really being played.
    hls.on(Hls.Events.LEVEL_SWITCHED, (_, data) => {
      const level = hls.levels[data.level];
      playing.textContent = levelName(level);
      if (!log) return;
      const item = document.createElement("li");
      item.textContent = `${video.currentTime.toFixed(1)} s: ${levelName(level)}`;
      log.append(item);
    });

    hls.on(Hls.Events.ERROR, (_, data) => {
      // hls.js recovers from the other errors by itself
      if (data.fatal) error.textContent = `Playback error: ${data.details}`;
    });

    hls.loadSource(url);
    hls.attachMedia(video);
  }

  // nextLevel changes at the next segment without stopping the video, and AUTO gives the control
  // back to hls.js. See https://github.com/video-dev/hls.js/blob/master/docs/API.md
  quality.addEventListener("change", () => {
    if (hls) hls.nextLevel = Number(quality.value);
  });

  setInterval(() => {
    if (!hls || !video.videoWidth) return;
    const bandwidth = (hls.bandwidthEstimate / 1e6).toFixed(1);
    // The size comes from the decoder: a second check of the label
    stats.textContent = `Mode: ${hls.autoLevelEnabled ? "Auto" : "manual"} | ` +
      `decoded size: ${video.videoWidth}x${video.videoHeight} | ` +
      `estimated bandwidth: ${bandwidth} Mbit/s`;
  }, 250);

  return { load, reset };
}
