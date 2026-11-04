import pandas as pd
import pytest

from cs_asr.asr import (FakeTranscriber, UnsupportedLanguage, check_language,
                        read_wav, resolve_model, transcribe_manifest)
from cs_asr.cli import main


def test_check_manifest_command(pilot, capsys):
    manifest, data = pilot
    assert main(["check-manifest", str(manifest), "--data-root", str(data)]) == 0
    out = capsys.readouterr().out
    assert "Utterances: 3" in out and "OK" in out


def test_check_manifest_command_fails_on_errors(pilot, capsys):
    manifest, data = pilot
    assert main(["check-manifest", str(manifest), "--data-root", str(data / "wrong")]) == 1
    assert "FAILED" in capsys.readouterr().out


def test_transcribe_then_score_end_to_end_with_fake_model(pilot, tmp_path, capsys):
    manifest, data = pilot
    out = tmp_path / "hyp.csv"
    code = main(["transcribe", "--manifest", str(manifest), "--data-root", str(data),
                 "--model", "fake", "--language", "lug", "--out", str(out)])
    assert code == 0
    df = pd.read_csv(out)
    assert list(df["model"].unique()) == ["fake"] and df["hypothesis"].str.startswith("[fake").all()
    capsys.readouterr()
    assert main(["score", str(out), "--out", str(tmp_path / "table.csv")]) == 0
    printed = capsys.readouterr().out
    assert "all" in printed and "mixed" in printed and (tmp_path / "table.csv").exists()


def test_score_without_hypotheses_gives_a_clear_error(pilot, capsys):
    manifest, _ = pilot
    assert main(["score", str(manifest)]) == 1
    assert "csasr transcribe" in capsys.readouterr().err


def test_mms_has_no_auto_detect_and_fails_before_loading(pilot, capsys, tmp_path):
    manifest, data = pilot
    code = main(["transcribe", "--manifest", str(manifest), "--data-root", str(data),
                 "--model", "mms", "--language", "auto", "--out", str(tmp_path / "x.csv")])
    assert code == 1 and "does not support 'auto'" in capsys.readouterr().err


def test_model_names_resolve():
    assert resolve_model("facebook/mms-1b-all") == "mms"
    assert resolve_model("sunbird-whisper") == "sunbird-whisper"
    with pytest.raises(ValueError):
        resolve_model("gpt-4")
    check_language("sunbird-whisper", "auto")
    with pytest.raises(UnsupportedLanguage):
        check_language("mms", "auto")


def test_read_wav_returns_floats(pilot):
    _, data = pilot
    wave_ = read_wav(data / "raw/spk01/a.wav")
    assert wave_.dtype.name == "float32" and len(wave_) == 32000


def test_transcribe_manifest_accepts_a_transcriber(pilot, tmp_path):
    manifest, data = pilot
    df = transcribe_manifest(manifest, model="fake", language="eng", data_root=data,
                             out=tmp_path / "o.csv", transcriber=FakeTranscriber())
    assert len(df) == 3 and (df["language"] == "eng").all()
