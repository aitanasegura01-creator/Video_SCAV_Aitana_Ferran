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

## Repository structure

```
Video_SCAV/
├── README.md            # This file (general overview)
├── requirements.txt     # Python libraries used in the labs
├── .gitignore
└── first_seminar/       # Each deliverable has its own folder and README
```

## General setup

Requirements: Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html). All the labs can also be run directly in Google Colab.

```bash
git clone https://github.com/aitanasegura01-creator/Video_SCAV.git
cd Video_SCAV
pip install -r requirements.txt
```

## Technologies

Python · NumPy · SciPy · Matplotlib · Pillow · PyWavelets · FFmpeg · pytest · Google Colab

## Use of AI

- We used an AI assistant (Claude) to help organize this repository: writing the README files and creating the `requirements.txt` and `.gitignore`. We reviewed all the content and adapted it to our work.
- When a lab asks for the use of AI, it is explained in that lab's folder.

## Note about the commits

Some labs were done together on a single shared Colab notebook, so some commits were made from one account only. Both authors contribute equally to the work.
