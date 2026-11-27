import importlib.util
from pathlib import Path

import pytest

pa = pytest.importorskip("pyarrow")  # only needed to build the word list; not installed in CI
pq = pytest.importorskip("pyarrow.parquet")
LocalFileSystem = pytest.importorskip("fsspec.implementations.local").LocalFileSystem

spec = importlib.util.spec_from_file_location(
    "build_wordlist", Path(__file__).resolve().parents[1] / "scripts" / "build_wordlist.py")
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)


def write(path, **cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table(cols), path)


def test_reads_luganda_text_and_skips_test_split_and_other_languages(tmp_path):
    root = tmp_path / "salt"
    write(root / "multispeaker-lug/train-00000.parquet", text=["Webale nnyo, emmere ennungi.", "Webale."], audio=[b"x", b"y"])
    write(root / "multispeaker-lug/test-00000.parquet", text=["leaked test sentence"], audio=[b"z"])
    write(root / "multispeaker-eng/train-00000.parquet", text=["english only here"], audio=[b"w"])
    write(root / "text-all/train-00000.parquet", eng=["thank you"], lug=["Abaana n'abantu"])
    sentences, used = bw.salt_text(LocalFileSystem(), [str(root)])
    words = [w for s in sentences for w in bw.words_of(s)]
    assert "webale" in words and "emmere" in words and "abaana" in words and "n'abantu" in words
    assert "leaked" not in words and "english" not in words and "thank" not in words
    assert len(used) == 2


def test_words_of_keeps_apostrophes_and_drops_numbers():
    assert bw.words_of("Ky’akasooli 2026, n'abantu!") == ["ky'akasooli", "n'abantu"]


def test_is_test_looks_only_below_the_dataset_folder():
    assert bw.is_test("datasets/Sunbird/salt/multispeaker-lug/test-00000-of-00001.parquet", "datasets/Sunbird/salt")
    assert bw.is_test("datasets/Sunbird/salt@refs/convert/parquet/multispeaker-lug/test/0000.parquet",
                      "datasets/Sunbird/salt@refs/convert/parquet")
    assert not bw.is_test("/tmp/test_run/salt/multispeaker-lug/train-0.parquet", "/tmp/test_run/salt")
    assert not bw.is_test("datasets/Sunbird/salt/multispeaker-lug/train-00000.parquet", "datasets/Sunbird/salt")


def test_dictionary_adds_luganda_words_and_drops_english_looking_ones(tmp_path):
    root = tmp_path / "dict"
    write(root / "data/train-00000.parquet", English=["thank", "the cat sat"], Luganda=["okwebaza; t. you", "ekibbo; v.i"])
    lug, eng, used = bw.dictionary_pairs(LocalFileSystem(), str(root))
    assert len(used) == 1 and len(lug) == 2
    eng_vocab = {w for e in eng for w in bw.words_of(e)}
    from collections import Counter
    added, dropped = bw.dictionary_words(lug, eng_vocab | {"you"}, Counter({"webale": 4}))
    assert "okwebaza" in added and "ekibbo" in added
    assert "you" not in added and dropped == 1
    assert "t" not in added and "v" not in added and "i" not in added


def test_dictionary_ignores_files_without_both_columns(tmp_path):
    root = tmp_path / "dict"
    write(root / "data/train-00000.parquet", text=["something"])
    assert bw.dictionary_pairs(LocalFileSystem(), str(root))[2] == []


def test_pairs_file_has_one_entry_per_line(tmp_path):
    out = tmp_path / "pairs.tsv"
    n = bw.write_pairs(out, ["emmere;\n v.i", "", "okwebaza"], ["food", "x", "to thank"])
    assert n == 2
    assert out.read_text(encoding="utf-8").splitlines() == ["emmere; v.i\tfood", "okwebaza\tto thank"]


def test_dictionary_pairs_stay_aligned_when_a_cell_is_empty(tmp_path):
    root = tmp_path / "dict"
    write(root / "data/train-00000.parquet", English=["one", None, "three"], Luganda=["emu", "bbiri", "ssatu"])
    lug, eng, _ = bw.dictionary_pairs(LocalFileSystem(), str(root))
    assert list(zip(lug, eng)) == [("emu", "one"), ("ssatu", "three")]
