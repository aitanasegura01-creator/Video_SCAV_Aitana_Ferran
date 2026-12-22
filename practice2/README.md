# Practice 2 – Codec Wars

Multi-codec video converter and streaming backend (FastAPI + FFmpeg).

## Videos

- [Final video (Exercise 10)](https://drive.google.com/file/d/1WrM7OQZa4trCRFyNk_IwxmYUJCkQHCfp/view?usp=sharing) – 3-minute tour of the API, which also shows the web GUI working (Exercise 6).
- [HLS quality switching (Exercise 5)](https://drive.google.com/file/d/1WCh2v1wCYwop4QJw9OL7SJmDB8-4Xqln/view?usp=sharing) – the player going from 1080p to 360p and back.

## Other deliverables

- [Reflection (Exercise 10)](REFLECTION.md)
- [Pull request #10 (Exercise 7)](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/pull/10) – with the AI review and our merge decision.
- [Evaluation of the agent (Exercise 9)](AI_EVALUATION.md)

## Run

From `practice2/`:

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

The interactive documentation of every endpoint, including the ones inherited from Seminar 2,
is at `http://localhost:8000/docs`.

## Endpoints

- `GET /codecs` – target codecs (VP8, VP9, H.265, AV1), the FFmpeg encoder of each one and
  whether it is available in this FFmpeg build.

  ```bash
  curl http://localhost:8000/codecs
  ```
- `POST /convert` – converts the uploaded video to `codec`: `vp8` or `vp9` (WebM, Opus), `h265`
  or `av1` (MP4, AAC). Optional: `bitrate` (kbit/s) and `height` (even, keeps the aspect ratio).
  Only the first audio track is kept, as stereo.

  ```bash
  curl -F video=@input.mp4 -F codec=vp9 http://localhost:8000/convert -o output.webm
  curl -F video=@input.mp4 -F codec=av1 -F bitrate=1000 -F height=720 \
    http://localhost:8000/convert -o output.mp4
  ```
- `POST /ladder` – encodes the uploaded video as an H.264 ABR ladder (MP4, AAC): 1080p at 4500,
  720p at 2500, 480p at 1000 and 360p at 600 kbit/s, with aligned keyframes every 4 s. It never
  upscales: the rungs taller than the video are skipped, and a video smaller than all of them
  gives one rendition with its own size at 600 kbit/s. The ladder is `ENCODING_LADDER` in
  `services/ladder.py`. It returns a JSON with the `path` of each file, which stays in the temp
  folder of the server, or a ZIP with `as_zip=true` (nothing is kept in the server).

  ```bash
  curl -F video=@input.mp4 http://localhost:8000/ladder
  curl -F video=@input.mp4 -F as_zip=true http://localhost:8000/ladder -o ladder.zip
  ```
- `POST /hls` – encodes the uploaded video with the ladder of `/ladder` and packages it as an HLS
  stream, without a second encoding: one playlist per rendition with `.ts` segments of 4 s, and
  `master.m3u8`. It returns a JSON with `master_url`, `player_url` and the data of each rendition.
  The streams are kept in `hls_output/` (ignored by git): delete its content to free the space.
- `GET /hls/<stream_id>/<file>` – static files of the streams (playlists and segments).
- `GET /player?src=<master_url>` – web player (hls.js) with a quality selector and a label with the
  rendition that is being played.

  ```bash
  curl -F video=@input.mp4 http://localhost:8000/hls
  curl http://localhost:8000/hls/<stream_id>/master.m3u8
  ```

- `GET /` – web GUI: upload a video, choose convert, ladder or HLS, follow the progress and play the
  result. Plain HTML, CSS and JavaScript in `app/static/`, without a build step.
- `POST /jobs` – the work of `/convert`, `/ladder` or `/hls` in the background: `action` is `convert`
  (with `codec`), `ladder` or `hls`. It answers at once (HTTP 202) with a `job_id`. The jobs run one
  at a time, in order.
- `GET /jobs` – list of all the jobs, newest first (`[]` if there are none), with the fields of
  `GET /jobs/<job_id>`. Optional: `status`, to get only the jobs with that status.
- `GET /jobs/<job_id>` – `status` (`queued`, `running`, `completed`, `failed`), `progress` (0-100,
  measured with FFmpeg's `-progress`), `current_step`, `result` (URLs and data of the files),
  `error` and `created_at` (UTC). The jobs are kept in memory, so they are lost when the server stops.
- `GET /outputs/<job_id>/<file>` – static files of the convert and ladder jobs. They are kept in
  `jobs_output/` (ignored by git): delete its content to free the space. The HLS ones are in `/hls/`.

  ```bash
  curl -F video=@input.mp4 -F action=convert -F codec=av1 http://localhost:8000/jobs
  curl -F video=@input.mp4 -F action=ladder http://localhost:8000/jobs
  curl http://localhost:8000/jobs/<job_id>
  curl http://localhost:8000/jobs
  curl "http://localhost:8000/jobs?status=completed"
  ```

## Web GUI in Google Colab

Run these **cells in the notebook** (not in the terminal), with the real path of the repo:

1. Install the dependencies and start the server in the background:

   ```python
   !pip install -q -r /content/Video_SCAV_Aitana_Ferran/practice2/requirements.txt
   import subprocess
   server = subprocess.Popen(
       ["python", "-m", "uvicorn", "app.main:app", "--port", "8000"],
       cwd="/content/Video_SCAV_Aitana_Ferran/practice2",
   )
   ```
2. Wait a few seconds and open the GUI:

   ```python
   from google.colab import output
   output.serve_kernel_port_as_window(8000)  # link to a new tab
   ```

   If the tab does not load (some browsers block the cookies it needs), show it in the notebook:

   ```python
   output.serve_kernel_port_as_iframe(8000, height=1100)
   ```
3. Stop the server at the end with `server.terminate()`. The encoding in progress stops too.

The file is uploaded from our computer, so `bbb_20s.mp4` has to be downloaded from Drive first. Use
short clips: the 20 s one takes between one and a few minutes. H.265 is not supported by every
browser: if it cannot play the result, the page says so and the file can be downloaded.

## HLS player in Google Colab

The server runs in the Colab machine, so `localhost` does not work in our browser: Colab has to
expose the port. Run this in **cells of the notebook** (`google.colab.output` does not work from
the terminal). Use the real path of the repo and of the video.

1. Start the server in the background:

   ```python
   import subprocess
   server = subprocess.Popen(
       ["python", "-m", "uvicorn", "app.main:app", "--port", "8000"],
       cwd="/content/Video_SCAV_Aitana_Ferran/practice2",
   )
   ```
2. Create the stream (the 20 s clip takes about a minute and a half):

   ```python
   import json
   video = "/content/drive/MyDrive/S2_videos/bbb_20s.mp4"
   response = !curl -s -F video=@{video} http://localhost:8000/hls
   player_url = json.loads("".join(response))["player_url"]
   ```
3. Open the player:

   ```python
   from google.colab import output
   output.serve_kernel_port_as_window(8000, path=player_url)  # link to a new tab
   ```

   Colab marks this function as deprecated, because some browsers block the cookies it needs. If
   the tab does not load, show the player inside the notebook:

   ```python
   output.serve_kernel_port_as_iframe(8000, path=player_url, height=850)
   ```
4. Stop the server at the end with `server.terminate()`.

To record the quality changes:
- **Manual:** choose a rendition. The label changes when the next segment starts (up to about 5 s).
- **Auto:** open the DevTools of the browser (F12), tab *Network*, tick *Disable cache* and choose
  a slow profile (a custom one of 1200 kbit/s goes down to 360p). With *No throttling* it goes up
  again, but not at once: with the 20 s clip it needs one or two loops.

## Experiments

- `scripts/ex3_codec_wars.py` – compares the 4 codecs at 1000 kbit/s (encoding time, file size,
  real bitrate and VMAF) and saves the results in `evidence/ex3_codec_wars.*`. It needs an FFmpeg
  build with `libvmaf`, by default `/content/ffmpeg-vmaf/ffmpeg`.

  ```bash
  FFMPEG_VMAF=/path/to/ffmpeg python scripts/ex3_codec_wars.py --video input.mp4
  ```
