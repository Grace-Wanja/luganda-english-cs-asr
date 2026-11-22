# Decisions (latest source of truth)

Last updated: 2026-11-04

## Scope
- Final-year project: code-switched Luganda-English speech recognition. Nothing else.
- Out of scope: financial scoring, Tunda, other Ugandan languages. (Lecturers said the first proposal held about three projects; the second and third are parked.)
- No new model is trained. The contribution is the annotated benchmark and the error analysis.
- Deliverable (3 Nov 2026): the work must be packaged end to end, not left as notebooks. That means an installable evaluation package, a hosted API around the pretrained models, and a phone-friendly web page (GitHub Pages) to try them. Mr. Osolo suggested a mobile app because a plain web page is not presentable enough; a web page installable on the phone is the proposed answer, to be confirmed with him. Ordered steps: [docs/mvp-pipeline.md](docs/mvp-pipeline.md).

## Problem
No annotated Luganda-English code-switched speech exists to train or measure recognisers. Pretrained models are untested on it, and we don't know where they fail.

## Core plan (Pipeline A: needs nobody's permission)
(Updated 3 Nov 2026 to match the mid-semester one-pager of 14 Oct, which is more recent than the original numbers.)
1. Record about 1 h of consented speech from 8-10 speakers (stretch: 2 h). So far (reported 4 Nov 2026): 16 min from 4 speakers, all consented. Measured 21 Nov 2026: two recorded conversations, 16 min 18 s in total (conv01 5:14, conv02 11:04); conv01 has 3 speakers and gives 39 single-turn clips (5.0 min). Speaker count across both still to confirm once conv02 is labelled. About 6 more speakers at about 7 min each would reach 1 h.
2. Annotate with written rules for loanwords versus true switches ([docs/annotation_rules_v0.md](docs/annotation_rules_v0.md)).
3. Evaluate pretrained models (MMS-1B-All and Sunbird Whisper large-v3) with stratified WER: Luganda / English / mixed utterances, later switch points and mixed words. Include a language-setting test: Luganda, English, auto-detect.
4. Error analysis.
5. Future work: few-shot fine-tuning, only after the benchmark is done. No model is trained in this project.

## Upgrades (only if access is granted)
- B: Makerere Radio Speech Corpus (20 h transcribed + guideline) for rules, a natural-switching pilot and a Luganda control set.
- C: B plus Makerere fine-tuned checkpoint, Yogera app, and Sunbird ASR model.
- If denied or no reply after about two weeks: carry on with A.

## Open items
- [ ] Submission date and weekly hours (needed for dated milestones)
- [ ] Lecturer to introduce us to the Makerere AI Lab contact; then send the access email
- [ ] Confirm MMS-1B-all covers Luganda (model card)
- [ ] Confirm licences: Common Voice, SALT, Dataverse text
- [ ] Ask Makerere: may we add tags to a private copy of the CC BY-NC-ND corpus?
- [ ] UCU ethics route and consent form
- [x] Annotation rules v0 drafted (19 Oct 2026). Still to do: spelling decisions, native Luganda speaker check
- [x] Consent for the first 4 speakers (16 min): Grace confirmed on 4 Nov 2026 that they had consented. Keep the signed or recorded consent off GitHub, and use the UCU consent form for the next speakers
- [ ] Ask Mr. Osolo: is a phone-installable web page enough for the app requirement, and what response time is acceptable for the demo?
- [ ] Choose where to host the models (not tested yet; see Step 5 in the MVP pipeline)
- [ ] Luganda speaker to check FLEURS reference spellings (e.g. emere vs emmere)
- [ ] Rewrite Research Intro draft 3 without the finance framing; ~~add the Makerere single-language-guideline point to the SLR~~ (CORRECTED 15 Oct 2026: do NOT add a 'single-language guideline' claim; Mukiibi et al. 2022 does not say this. It says guidelines were written by Luganda linguists and is silent on English words and code-switching.)

## Rules of the repo
- Never commit audio, data, model files, consent forms or speaker details (see .gitignore).

## Results so far
- 2026-10-13: MMS-1B-all (Luganda adapter) on 20 FLEURS lg_ug test clips: WER 0.408 (397 words). Small sample. Reading the rows, much of it is spelling and spacing (word boundaries, apostrophes, double consonants, reference typos), not mishearing. Plan: report CER and cer_loose beside WER, and settle spacing/apostrophe/loanword spelling in the annotation rules.
- 2026-10-13: Same model on all 723 FLEURS lg_ug test clips (339 unique sentences, about 2 speakers each): WER 0.399, CER 0.079, cer_loose 0.071 (12,661 words). results/mms_fleurs_test_full.csv.
  - Words: 63% correct, 32% substituted, 4% deleted, 3% inserted.
  - Of 3,958 one-to-one substituted words, 62% are within 1-2 characters of the reference. Another 157 reference words differ only by spaces/apostrophes.
  - Reference spelling looks non-standard in places (model writes "emmere", "ekkalaamu" where the reference has "emere", "ekalaamu"); a Luganda speaker should confirm before we claim it.
  - Foreign names are spelled phonetically ("recep tayyip erdoğan" -> "recapt type e dogan").
  - By FLEURS gender code (0 = male if the class order is male/female): 0 -> WER 0.451 (174 clips); 1 -> 0.383 (549 clips). Number of speakers unknown, so no conclusion yet.
  - Takeaway: read-speech baseline is about 40% WER but only about 8% CER. The code-switched test set will be compared against this.
- 2026-10-13: SALT multispeaker-lug (access granted; CC-BY-SA-4.0), test split, 99 clips, 746 words, 28 speakers: WER 0.209, CER 0.030, cer_loose 0.024. results/mms_salt_lug.csv.
  - Ignoring doubled letters (e.g. kkooti vs kooti), WER drops to 0.160, so about 5 points come from consonant and vowel length.
  - SALT references use standard doubling; FLEURS ones look inconsistent. This may explain part of the FLEURS gap (0.399 vs 0.209), but different sentences and speakers, so not proven.
  - English names inside Luganda sentences fail ("West Nile press association" -> "west nightr presc association"); loanwords like America/kolona are spelled Luganda-style. Small, but it is the loanword-versus-switch question for the annotation rules.

## Model and data findings (2026-10-13)
- Sunbird/asr-whisper-large-v3-salt (gated, access granted, MIT): trained on SALT, Common Voice (Luganda, Swahili, Kinyarwanda), FLEURS and Makerere Yogera. So SALT and FLEURS are not clean tests for it; only our own recordings are. Its own reported Luganda WER: 0.142 (SALT text), CER 0.029; Ugandan English WER 0.018.
- It needs a language token per run (lug or eng, or auto-detect). Code-switched speech forces a choice: a planned experiment (lug vs eng vs auto).
- Makerere on Hugging Face: no official ASR checkpoint found. AI-Lab-Makerere/lg_en and en_lg look like translation models (unverified). allandclive/MakerereRadioSpeech_20Hrs is a third-party re-upload of the 20 h radio corpus, no licence shown; original is CC BY-NC-ND 4.0 on Zenodo (restricted). Not used until supervisor and Makerere confirm.

- 2026-10-13: Sunbird/asr-whisper-large-v3-salt (language token for lug prints as <|ba|>, which is expected: the model reuses an old token slot) on SALT multispeaker-lug test, 99 clips, 746 words: WER 0.133 (MMS 0.209). In-domain for this model (trained on SALT), so not a fair head-to-head. CER not yet computed (CSV not in repo).
- Makerere on Hugging Face, checked via page fetch: AI-Lab-Makerere/lg_en is a Marian machine-translation model (AutoNLP), not speech. en_lg not opened, probably the same. satvik-dixit/asr_makerere has no model card (unknown). allandclive/MakerereRadioSpeech_20Hrs: personal account, card gives no source, licence or authors; relation to the official Zenodo release unconfirmed.
- 2026-10-13: Scored results/whisper_salt_lug.csv: Sunbird Whisper (lug token) on SALT test, 99 clips, 746 words: WER 0.133, CER 0.024, cer_loose 0.022; 42/99 sentences exact (MMS: 26/99, WER 0.209, CER 0.030). Ignoring doubled letters: Whisper 0.106, MMS 0.160. Whisper kept "West Nile Press Association" as English; MMS wrote "west nightr presc association". Whisper trained on SALT, so in-domain; hypothesis only: it handles embedded English better. To test on real code-switched speech.
- Makerere Radio Speech Corpus, read via the paper (Mukiibi et al., LREC 2022, pp. 1945-1954; https://aclanthology.org/2022.lrec-1.208/; arXiv 2206.09790): 155 h released on Zenodo (doi 10.5281/zenodo.5855017), of which 20 h human-transcribed. Transcripts: written by Luganda linguists' guidelines, numbers as words, no punctuation, diacritics normalised; no stated rules for English words or code-switching. Verified against the full paper text (15 Oct 2026): Table 1 gives 155 h (20 transcribed + 1.4 + 4.6 + 129 untranscribed) but the text lists 6 + 135 + 20 = 161 h; paper says the released 20 h were used in experiments but also trained on 120.7 h radio (the 20 h is a permitted subset of that). Release contents (Zenodo description): 20 h transcribed, cleaned.csv, uncleaned.csv (tags like [um], speakers A/B), the transcription guide, 6 h + 135 h untranscribed. Licence discrepancy: Zenodo description and paper say CC BY-NC-ND 4.0, but the Zenodo metadata sidebar says CC BY 4.0; files are Restricted and the record asks users to 'reach out officially'. Follow the stricter BY-NC-ND until the Lab confirms. Paper has no code-switching discussion, but its examples show loanwords/English in transcripts ('covid', 'kovidi', 'kolona'). Its Luganda baseline: WER 47% radio, 33% Common Voice (Coqui STT). Paper lists contacts: Katumba and Nakatumba-Nabende at mak.ac.ug.
