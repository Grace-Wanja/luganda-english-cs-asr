import csv
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "transcribe_ui", Path(__file__).resolve().parents[1] / "scripts" / "transcribe_ui.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


def test_clean_reference_lowercases_and_drops_punctuation():
    assert ui.clean_reference("  Webale  NNYO, okay?! ") == "webale nnyo okay"
    assert ui.clean_reference("n’abantu ab-ange.") == "n'abantu ab-ange"


def test_flags_keep_other_notes():
    assert ui.set_flags("overlap; long: check", True, False) == "overlap; long: check; unsure"
    assert ui.set_flags("overlap; unsure", False, False) == "overlap"


def test_save_writes_only_the_three_columns(tmp_path):
    man = tmp_path / "pilot.csv"
    cols = ["utt_id", "audio_path", "speaker_id", "reference", "utt_type", "notes"]
    with open(man, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerow(["conv01_0001", "clips/conv01/conv01_0001.wav", "spk01", "", "", "overlap"])
        w.writerow(["conv01_0002", "clips/conv01/conv01_0002.wav", "spk02", "", "", ""])
    m = ui.Manifest(man, tmp_path)
    m.save("conv01_0001", "Nja kujja Tomorrow.", "mixed", unsure=True, unclear=False)
    m.save("conv01_0002", "anything", "luganda", unsure=False, unclear=True)
    rows = list(csv.DictReader(open(man, encoding="utf-8")))
    assert rows[0]["reference"] == "nja kujja tomorrow" and rows[0]["utt_type"] == "mixed"
    assert rows[0]["notes"] == "overlap; unsure" and rows[0]["audio_path"].endswith("0001.wav")
    assert rows[1]["reference"] == "" and rows[1]["notes"] == "unclear"
    assert (tmp_path / "pilot.csv.bak").is_file()
    assert ui.is_done(rows[0]) and ui.is_done(rows[1])


def test_bad_type_and_unknown_clip_are_refused(tmp_path):
    man = tmp_path / "pilot.csv"
    man.write_text("utt_id,audio_path,speaker_id,reference,utt_type\na_0001,clips/a.wav,spk01,,\n", encoding="utf-8")
    m = ui.Manifest(man, tmp_path)
    for call in (lambda: m.save("a_0001", "x", "code-switched", False, False),
                 lambda: m.save("nope", "x", "mixed", False, False)):
        try:
            call()
            assert False, "should have raised"
        except (ValueError, KeyError):
            pass


def test_audio_outside_data_folder_is_not_served(tmp_path):
    man = tmp_path / "pilot.csv"
    man.write_text("utt_id,audio_path,speaker_id,reference,utt_type\na_0001,../secret.wav,spk01,,\n", encoding="utf-8")
    (tmp_path.parent / "secret.wav").write_bytes(b"x")
    assert ui.Manifest(man, tmp_path).audio_file("a_0001") is None


def test_unknown_words_need_both_lists_and_skip_known_parts():
    from collections import Counter
    lug, eng = Counter({"nja": 5, "kujja": 3, "abantu": 9}), Counter({"tomorrow": 4, "okay": 2})
    assert ui.unknown_words("nja kujja tomorrow n'abantu ab-ange xyzw", lug, eng) == ["ab-ange", "xyzw"]
    assert ui.unknown_words("anything", lug, Counter()) == []
    assert ui.unknown_words("anything", Counter(), eng) == []


def test_check_note_is_written_and_replaced_on_each_save(tmp_path):
    man = tmp_path / "pilot.csv"
    with open(man, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["utt_id", "audio_path", "speaker_id", "reference", "utt_type", "notes"])
        w.writerow(["a1", "clips/a1.wav", "spk01", "", "", "overlap"])
    m = ui.Manifest(man, tmp_path)
    m.save("a1", "nja kujja", "luganda", False, False, unknown=["kujja"])
    assert m.find("a1")["notes"] == "overlap; check: kujja"
    m.save("a1", "nja kujja", "luganda", True, False, unknown=[])
    assert m.find("a1")["notes"] == "overlap; unsure"
    m.save("a1", "xx", "luganda", False, True, unknown=["xx"])
    assert m.find("a1")["notes"] == "overlap; unclear"


def _dict():
    d = ui.Dictionary()
    d.add("emmere", "food; meal")
    d.add("okwebaza", "to thank")
    return d


def test_lookup_status_similar_spellings_and_dictionary():
    from collections import Counter
    lug = Counter({"emmere": 30, "emere": 1, "nnyo": 50, "webale": 9, "okwebaza": 2})
    eng = Counter({"food": 3, "market": 2})
    res = {r["word"]: r for r in ui.lookup("emere nnyo market zzzz", lug, eng, _dict(), {"nnyo": "2026-11-27"})}
    assert res["nnyo"]["status"] == "confirmed" and res["nnyo"]["similar"] == []
    assert res["emere"]["status"] == "in word list" and res["emere"]["similar"][0][0] == "emmere"
    assert res["market"]["status"] == "english word"
    assert res["zzzz"]["status"] == "not found" and res["zzzz"]["entries"] == []
    r2 = ui.lookup("emmere food", lug, eng, _dict(), {})
    assert r2[0]["entries"] == [["emmere", "food; meal"]]
    assert r2[1]["from_english"] == [["emmere", "food; meal"]]  # an English meaning finds the Luganda word


def test_dictionary_file_and_approved_file_round_trip(tmp_path):
    f = tmp_path / "d.tsv"
    f.write_text("emmere\tfood\nbroken line without tab\n", encoding="utf-8")
    assert len(ui.Dictionary(f)) == 1
    a = tmp_path / "approved.tsv"
    a.write_text("nnyo\t2026-11-27\n\n", encoding="utf-8")
    assert ui.load_approved(a) == {"nnyo": "2026-11-27"}
    assert ui.load_approved(tmp_path / "missing.tsv") == {}
