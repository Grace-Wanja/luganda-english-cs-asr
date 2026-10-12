# Manifest format

One CSV row per utterance. UTF-8, header row required.

| column      | meaning                                                        |
|-------------|----------------------------------------------------------------|
| utt_id      | unique ID, e.g. `spk03_0012`                                   |
| audio_path  | path to a 16 kHz mono WAV (relative to `data/`)                |
| speaker_id  | anonymous ID, e.g. `spk03` (never a name)                      |
| reference   | the human transcript, following the annotation rules           |
| utt_type    | `luganda`, `english` or `mixed` (set by the annotation rules)  |

`utt_type` drives the stratified WER. Word-level language tags (needed for
switch-point error) come later and will get their own file.

Decisions still open (fill in once the annotation rules v0 exist):
- how loanwords versus true switches are labelled
- spelling conventions (e.g. the "covid" / "kovidi" case)
