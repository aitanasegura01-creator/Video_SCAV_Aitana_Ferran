# Exercise 10 - AI Code Review & Unit Tests

## The Prompt Used
**Prompt:** "I have a Python script (`first_seminar.py`) from a Computer Vision lab done in Google Colab. It contains classes for ColorTranslator (RGB/YUV), JPEGCompressor (DCT, Zigzag, RLE), MiniJPEGImage (full pipeline), and DWTProcessor. Please do two things: 1. Give me a code review with suggestions to improve the code. 2. Write a complete pytest suite (in a separate file test_first_seminar.py) to test the main methods. Keep the tests simple so they can run in Google Colab. Do not use cv2, only numpy and scipy."

## Review Table

| AI Suggestion | Accepted / Rejected | Why? |
| :--- | :--- | :--- |
| **Refactor to fix overwritten classes:** The AI noticed that `JPEGCompressor` is defined in Ex 6 and overwritten in Ex 7, losing the DCT methods. | **Accepted** | It is a real structural bug. If we import the file for testing, Ex 6 methods disappear. We merged the methods into one single class in my local testing file. |
| **Use `cv2.dct()` instead of `scipy.fftpack.dct()`** because it is faster. | **Rejected** | The lab rules explicitly state: *"Libraries allowed (scipy), or write it yourself"*. Using OpenCV (`cv2`) is forbidden for this exercise, and it hides the mathematical process. |
| **Vectorize the loops using NumPy** (e.g., replacing `for i in range(8)` with one-liner array operations). | **Rejected** | While it is faster and more "Pythonic", this is an academic exercise. Keeping explicit nested `for` loops makes it easier for the professor to read and verify the mathematical logic step-by-step. |
| **Add `pytest.approx`** in the color tests to handle floating-point precision errors. | **Accepted** | Computers cannot represent infinite decimals perfectly. Without `approx`, the RGB->YUV roundtrip test would fail due to tiny differences (e.g., `0.0000000001`). |
| **Wrap top-level code in `if __name__ == "__main__":`** to prevent execution during import. | **Rejected** | This is a Google Colab notebook where code is executed cell by cell. Wrapping everything would prevent visual outputs (like `plt.show()`) from appearing on the screen. |

## If a test fails, whose fault is it?
If a test fails, it is **the AI's fault** for not understanding the context of Google Colab. When we run `pytest`, the test will likely fail at the `import first_seminar` line because the original script contains Colab magics (`!wget`, `!ffmpeg`), which are invalid Python syntax. The AI wrote a test assuming the script was a standard `.py` file, not a Colab Notebook export.

However, it is also **partially my fault** for exporting the Colab notebook directly to a `.py` file without cleaning the IPython magics first. The AI correctly identified this structural issue in its review, but its generated tests still assumed a clean environment.
