import pandas as pd

from conftest import write_wav
from cs_asr.manifest import check_manifest


def edit(manifest, **changes):
    df = pd.read_csv(manifest, dtype=str, keep_default_na=False)
    for col, value in changes.items():
        df.loc[0, col] = value
    df.to_csv(manifest, index=False)


def test_valid_manifest_passes_and_reports_counts(pilot):
    manifest, data = pilot
    r = check_manifest(manifest, data_root=data)
    assert r.ok, r.errors
    assert (r.n_utts, r.n_speakers) == (3, 2)
    assert r.by_type == {"mixed": 1, "luganda": 1, "english": 1}
    assert abs(r.minutes - 0.1) < 1e-6  # 3 x 2 s


def test_missing_column_is_an_error(pilot):
    manifest, data = pilot
    pd.read_csv(manifest).drop(columns=["utt_type"]).to_csv(manifest, index=False)
    r = check_manifest(manifest, data_root=data)
    assert not r.ok and "utt_type" in r.errors[0]


def test_bad_utt_type_empty_reference_and_duplicate_id(pilot):
    manifest, data = pilot
    edit(manifest, utt_type="code-switched", reference="", utt_id="spk01_0002")
    r = check_manifest(manifest, data_root=data)
    text = " ".join(r.errors)
    assert "utt_type" in text and "empty reference" in text and "duplicate utt_id" in text


def test_audio_must_be_16k_mono_wav(pilot, tmp_path):
    manifest, data = pilot
    write_wav(data / "raw/spk01/a.wav", rate=44100)
    r = check_manifest(manifest, data_root=data)
    assert any("44100 Hz" in e for e in r.errors)


def test_missing_audio_and_unsafe_paths(pilot):
    manifest, data = pilot
    edit(manifest, audio_path="raw/spk01/nope.wav")
    assert any("not found" in e for e in check_manifest(manifest, data_root=data).errors)
    edit(manifest, audio_path="../secret.wav")
    assert any("relative" in e for e in check_manifest(manifest, data_root=data).errors)
    edit(manifest, audio_path="raw/spk01/a.mp3")
    assert any(".wav" in e for e in check_manifest(manifest, data_root=data).errors)


def test_speaker_name_is_a_warning(pilot):
    manifest, data = pilot
    edit(manifest, speaker_id="Grace")
    r = check_manifest(manifest, data_root=data)
    assert r.ok and any("anonymous" in w for w in r.warnings)


def test_long_utterance_warns(pilot):
    manifest, data = pilot
    write_wav(data / "raw/spk01/a.wav", seconds=31)
    r = check_manifest(manifest, data_root=data)
    assert r.ok and any("longer than 30" in w for w in r.warnings)


def test_no_audio_flag_skips_file_checks(pilot):
    manifest, _ = pilot
    r = check_manifest(manifest, data_root="/does/not/exist", check_audio=False)
    assert r.ok and r.minutes is None


def test_missing_file(tmp_path):
    r = check_manifest(tmp_path / "nope.csv")
    assert not r.ok


def test_clip_marked_unclear_may_have_no_reference(pilot):
    manifest, data = pilot
    df = pd.read_csv(manifest, dtype=str, keep_default_na=False)
    df["notes"] = ""
    df.loc[0, ["reference", "utt_type", "notes"]] = ["", "", "overlap; unclear"]
    df.to_csv(manifest, index=False)
    r = check_manifest(manifest, data_root=data)
    assert r.ok, r.errors
    assert any("unclear" in w for w in r.warnings)
