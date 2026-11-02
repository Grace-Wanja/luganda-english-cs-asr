"""The csasr command line.

    csasr check-manifest data/manifests/pilot.csv
    csasr transcribe --manifest data/manifests/pilot.csv --model mms --language lug --out results/mms_pilot.csv
    csasr score results/mms_pilot.csv
"""
from __future__ import annotations

import argparse
import sys

from . import __version__


def _check_manifest(args: argparse.Namespace) -> int:
    from .manifest import check_manifest

    report = check_manifest(args.manifest, data_root=args.data_root, check_audio=not args.no_audio)
    print(report.summary())
    return 0 if report.ok else 1


def _score(args: argparse.Namespace) -> int:
    import pandas as pd

    from .evaluate import stratified_wer

    df = pd.read_csv(args.hypotheses, dtype=str, keep_default_na=False)
    needed = {"reference", "hypothesis", args.group_col}
    if not needed <= set(df.columns):
        print(f"error: the CSV needs the columns {', '.join(sorted(needed))}. "
              "Run `csasr transcribe` first.", file=sys.stderr)
        return 1
    table = stratified_wer(df, group_col=args.group_col)
    print(table.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    if args.out:
        table.to_csv(args.out, index=False)
    return 0


def _transcribe(args: argparse.Namespace) -> int:
    from .asr import UnsupportedLanguage, transcribe_manifest

    try:
        transcribe_manifest(args.manifest, model=args.model, language=args.language,
                            data_root=args.data_root, out=args.out)
    except (UnsupportedLanguage, ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args.out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="csasr", description=__doc__.strip().splitlines()[0])
    p.add_argument("--version", action="version", version=f"csasr {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check-manifest", help="check a manifest CSV and its audio files")
    c.add_argument("manifest")
    c.add_argument("--data-root", default="data", help="folder that audio_path is relative to")
    c.add_argument("--no-audio", action="store_true", help="check the CSV only, not the audio files")
    c.set_defaults(func=_check_manifest)

    t = sub.add_parser("transcribe", help="run a model over a manifest and write hypotheses")
    t.add_argument("--manifest", required=True)
    t.add_argument("--model", default="mms", help="mms, sunbird-whisper, or fake (no model, for a dry run)")
    t.add_argument("--language", default="lug", choices=["lug", "eng", "auto"])
    t.add_argument("--data-root", default="data")
    t.add_argument("--out", required=True)
    t.set_defaults(func=_transcribe)

    s = sub.add_parser("score", help="print WER, CER and cer_loose, overall and per group")
    s.add_argument("hypotheses", help="CSV from `csasr transcribe`")
    s.add_argument("--group-col", default="utt_type")
    s.add_argument("--out", help="also save the table as CSV")
    s.set_defaults(func=_score)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
