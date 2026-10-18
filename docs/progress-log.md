# Progress log

Final year project: Luganda-English code-switching ASR.
One entry per working day, newest at the bottom. Add entries with `scripts/log_progress.sh "what I did"`.
Detailed numbers and decisions live in `decisions.md`.

## 2026-10-13
- Fixed the scorer: curly apostrophes now map to straight ones; added CER and a spacing/apostrophe-insensitive CER.
- Recorded the MMS-1B-all baseline on FLEURS Luganda (723 clips): WER 0.399, CER 0.079.
- Added SALT Luganda baselines for MMS (WER 0.209) and Sunbird Whisper (WER 0.133).
- Checked Makerere Hugging Face pages and the Sunbird Whisper model card for usable checkpoints and licences.
- Made the Colab notebook rerunnable and able to push results to GitHub.

## 2026-10-18
- Added this daily progress log and the `scripts/log_progress.sh` helper so each working day leaves a dated commit.
- Set up a daily evening reminder to log and push work.
