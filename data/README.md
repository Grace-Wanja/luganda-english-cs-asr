# data/

Everything in this folder except this file is ignored by Git.
Audio, transcripts, consent forms and speaker details stay on your machine
(or Google Drive), never in the repo.

Suggested layout (create locally):

    data/
      raw/            original recordings, one folder per speaker ID
      annotated/      ELAN / transcript files
      manifests/      CSV manifests (see docs/manifest_format.md)
      external/       Common Voice, SALT, radio corpus (if granted)
