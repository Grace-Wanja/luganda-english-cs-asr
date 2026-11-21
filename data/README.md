# data/

Everything in this folder except this file is ignored by Git.
Audio, transcripts, consent forms and speaker details stay on your machine
(or Google Drive), never in the repo.

Suggested layout (create locally):

    data/
      raw/            original recordings, one folder per conversation (conv01, conv02...)
                      with its Audacity label file next to it (conv01.m4a + conv01.txt)
      clips/          short clips made by scripts/split_clips.py
      annotated/      ELAN / transcript files
      manifests/      CSV manifests (see docs/manifest_format.md)
      external/       Common Voice, SALT, radio corpus (if granted)
