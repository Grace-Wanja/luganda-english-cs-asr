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

## 2026-11-21 to 2026-11-22
- Measured the own recordings: two conversations, conv01 5 min 14 s and conv02 11 min 4 s (16 min 18 s in total). Several people speak in each, with some overlap.
- Changed the data plan for conversations: speaker turns are labelled by hand in Audacity, then cut into clips. Added `scripts/split_clips.py` (labels mode and pause mode) and fixed it for labels typed without a space and for clicks without a drag.
- Labelled conv01 (39 turns, 3 speakers) and cut it into 39 clips, 5.0 min, all 16 kHz mono. 3 clips are marked overlap.
- Built a browser tool for transcribing clips (`scripts/transcribe_ui.py`) with Luganda spelling suggestions from SALT text (PR #43, merged).
- Next: transcribe conv01, label and cut conv02, then run both models on the clips.

## 2026-11-23
- Prepared the walkthrough for the supervisor meeting: scope from `decisions.md`, baseline results, the 39 cut clips from conv01, the transcription tool and the annotation rules.
- Set up the demo path: `02_serve_api` notebook on a Colab GPU, with the demo page pointed at its tunnel link.
- Still open: speaker count across both conversations, consent coverage for every speaker, and the final title.
- Next: transcribe the first 10 conv01 clips, label and cut conv02, then run both models on the clips.

## 2026-11-27
- Built the Luganda spelling list from SALT text (30,295 words, test split excluded) and used the transcription tool on the first conv01 clips.
- Added a second spelling source, an open English-Luganda dictionary, and an English word list, so the spelling list does not depend on SALT alone.
- The tool now fills the notes column itself: `check: ...` lists words that are in neither list, so a Luganda speaker can review only those.
- Documented the spelling sources and their limits in the annotation rules.
- Added a look-up box to the transcription tool: type a word, a sentence or an English meaning to see whether each word is confirmed, in the word list or not found, similar spellings and dictionary entries. A word can be marked confirmed once a Luganda speaker or a trusted dictionary agrees (saved in `data/approved_spellings.tsv`).
- Finished typing the references for all 39 conv01 clips (36 count for scoring, 3 marked unclear).
- Added `notebooks/03_pilot_eval.ipynb` and `src/cs_asr/pilot.py`: runs both models in five language settings on the transcribed clips and scores them by clip type with a bootstrap interval. Only a numbers table can be pushed to GitHub.
- Next: run the notebook on conv01, then label and cut conv02.
