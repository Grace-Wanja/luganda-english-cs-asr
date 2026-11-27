# Annotation rules v0 (DRAFT)

Status: first draft for testing on the pilot recordings. Not yet checked by a native Luganda speaker. Every rule below is a working proposal, not a settled fact from the literature. Change it when the pilot shows it does not work, and record the change here with a date.

Last updated: 2026-10-19

## 1. Why these rules exist
The benchmark only means something if two people would label the same sentence the same way. These rules say what counts as Luganda, what counts as English, and how to tell a loanword from a true switch, so that errors can be reported by type.

## 2. Word labels
Every word in a transcript gets exactly one label.

| Label | Meaning |
|-------|---------|
| LUG | Luganda word |
| ENG | English word used as English: a true switch |
| LOAN | English-origin word that has become part of everyday Luganda |
| NAME | Person, place or organisation name |
| NUM | Number (written as words, see section 5) |
| UNSURE | Annotator cannot decide; goes to the second annotator |

## 3. Loanword or true switch? Working tests
Apply in order and stop at the first test that gives an answer.

1. Adaptation test. Is the word spoken or written with Luganda sound patterns and spelling? Example from the Makerere corpus paper: "covid" appears as "kovidi" and corona as "kolona". Adapted means LOAN.
2. Everyday-word test. Would speakers normally use a Luganda word here, and did the speaker choose English instead? If yes, ENG.
3. Span test. Two or more English words in a row, or an English phrase, means ENG.
4. Still undecided: label UNSURE. Do not guess.

Open question for the native-speaker check: tests 2 and 3 depend on what is "normal" Luganda. They need a Luganda speaker's judgement, not mine.

## 4. Utterance type and switch points
- Utterance type: Luganda-only, English-only, or mixed (contains both LUG and ENG).
- Switch point: the boundary between neighbouring words labelled LUG and ENG inside one utterance. LOAN words do not create a switch point.
- Errors are reported separately by word label and by distance from a switch point.

## 5. Transcription conventions
Follow the Makerere transcription guide where it applies, so results can be compared: numbers written as words, no punctuation, diacritics normalised.

Spelling sources and review. Spelling suggestions in the transcription tool come from two open sources, so the list does not rest on one dataset: the Luganda text of SALT (Sunbird, test split excluded) and the community English-Luganda dictionary `pkyoyetera/luganda_english_dataset` (Apache-2.0, known to contain some mistakes). Neither is a ground truth. SALT is also what the Sunbird Whisper model was trained on, so references that follow SALT spelling could favour that model slightly; this is reported as a limitation. The tool writes `check: ...` in the notes column listing words found in neither the Luganda nor the English list. The look-up box in the tool can mark a spelling as confirmed (`data/approved_spellings.tsv`, with the date); confirm a word only when a Luganda speaker or a dictionary named here agrees. Those words, and every clip marked `unsure`, go to a Luganda speaker for review, and the spellings they correct are recorded here.

Decisions made while transcribing conv01 (27 Nov 2026). All still need the native-speaker check.
- Non-speech (laughter, coughs, `um`, `mm`, `eh`, throat-clearing): not written. Words spoken while laughing are written. A clip with only laughter or noise is marked "can't make this clip out" and is left out of scoring. Never write `haha` or bracketed notes such as `[laughs]`.
- Small Luganda words and interjections that speakers mean as words (`kati`, `nno`, `bambi`, `ye`, `anha`) are kept, because a recogniser should output them. If the spelling is unknown, type the best guess, tick "not sure", and settle one spelling later.
- Repeated words (`kati kati`) are written as said. Words cut off halfway: write the part heard; tick "not sure" if the word is unclear.
- One spoken word that joins Luganda prefixes or endings to an English stem (for example `wogiexplaininga`, said as one word) stays ONE word, spelled as heard. It is not split into LUG and ENG parts. Word label: UNSURE until the native-speaker check decides between LOAN and a new label for mixed-inside-a-word forms. Count these separately in the error analysis.
- Names of people, products and places (`kaziconnect`, `gloria`) are written in lower case like every other word. They get the NAME label later.
- Pick one spelling for an English word and use it in every clip (for example `campaign`), so the same word is never spelled two ways.

Still to decide (record the decision here once made):
- [ ] Spacing and apostrophes in Luganda words
- [ ] Double consonants (the FLEURS check, e.g. emere vs emmere)
- [ ] Spelling of ENG words: English spelling or as heard
- [ ] Spelling of LOAN words: which spelling is the reference when speakers vary
- [ ] Lower case for everything, or keep case for names

## 6. Agreement check
A second annotator, ideally a native Luganda speaker, labels a sample of the pilot. Report the agreement and list the disagreements, because the disagreements show which rules are vague.

## 7. Examples
Only examples with a source go here. Everything else comes from the real recordings, after checking with a native speaker.

| Text | Label | Source |
|------|-------|--------|
| kovidi | LOAN | Mukiibi et al. 2022 (Makerere Radio Speech Corpus) |
| kolona | LOAN | Mukiibi et al. 2022 |
| (add from recordings) | | |

## 8. Never commit
Audio, transcripts of participants, consent forms and speaker details stay out of Git (see .gitignore).
