# Video_SCAV

Lab work for the **SCAV (Audio and Video Coding Systems)** course.
Each deliverable is in its own folder, with its own README explaining what was done and how to run it.

## Authors

| Name | Student ID |
|---|---|
| Aitana Segura | u198611 |
| Ferran Puyol | u189627 |

## Deliverables

| Folder | Topic | Status |
|---|---|---|
| [first_seminar](first_seminar/) | From RGB to JPEG: color spaces, chroma subsampling, DCT, RLE and DWT | ✅ Done |
| [seminar2](seminar2/) | MPEG-4 lab: FastAPI + FFmpeg endpoints (chroma, video info, BBB container, tracks, motion vectors, histogram, GOP, thumbnail) built with AI agents | ✅ Done |
| [practice1](practice1/) | JPEG as a service: FastAPI, Docker, FFmpeg and docker-compose | ✅ Done |
| [practice2](practice2/) | Codec Wars: multi-codec converter, encoding ladder, HLS streaming and web GUI, built and evaluated with AI agents | ✅ Done |

## Repository structure

```
Video_SCAV_Aitana_Ferran/
├── README.md            # This file (general overview)
├── requirements.txt     # Python libraries used in the labs
├── .gitignore
├── first_seminar/       # Each deliverable has its own folder and README
├── seminar2/
├── practice1/           # Practice 1 (see its README to run it)
└── practice2/           # Practice 2 (see its README to run it)
```

## General setup

Requirements: Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html). All the labs can also be run directly in Google Colab.

```bash
git clone https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran.git
cd Video_SCAV_Aitana_Ferran
pip install -r requirements.txt
```

## Technologies

Python · NumPy · SciPy · Matplotlib · Pillow · PyWavelets · FFmpeg · pytest · Google Colab

## Use of AI

- We used an AI assistant (Claude) to help organize this repository: writing the README files and creating the `requirements.txt` and `.gitignore`. We reviewed all the content and adapted it to our work.
- When a lab asks for the use of AI, it is explained in that lab's folder.

## Note about the commits

Some labs were done together on a single shared Colab notebook, so some commits were made from one account only. Both authors contribute equally to the work.
