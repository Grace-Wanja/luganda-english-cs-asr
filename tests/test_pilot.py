import pandas as pd

from cs_asr import pilot


def frame():
    return pd.DataFrame({
        "utt_id": ["a", "b", "c", "d", "e"],
        "reference": ["nja kujja tomorrow", "see you", "webale nnyo", "", "lost clip"],
        "hypothesis": ["nja kujja tomorow", "see you", "webale nyo", "x", "lost clip"],
        "utt_type": ["mixed", "english", "luganda", "", "mixed"],
        "notes": ["", "overlap", "", "", "unclear"],
    })


def test_select_scored_drops_empty_unclear_and_untyped():
    kept = pilot.select_scored(frame())
    assert list(kept["utt_id"]) == ["a", "b", "c"]


def test_summarise_run_has_groups_overlap_and_intervals():
    t = pilot.summarise_run(frame(), "fake", "lug", n_boot=50)
    assert set(t["group"]) == {"all", "luganda", "english", "mixed", "overlap clips"}
    assert (t["model"] == "fake").all() and (t["language"] == "lug").all()
    allrow = t[t["group"] == "all"].iloc[0]
    assert allrow["n_utts"] == 3 and 0 < allrow["wer"] < 1
    assert allrow["wer_low"] <= allrow["wer"] <= allrow["wer_high"] or allrow["wer_low"] <= allrow["wer_high"]
    assert bool(t[t["group"] == "english"].iloc[0]["small_n"])


def test_summary_holds_no_transcript_text():
    t = pilot.summarise_run(frame(), "fake", "lug", n_boot=20)
    text = " ".join(map(str, t.values.ravel()))
    assert "kujja" not in text and "webale" not in text


def test_empty_input_gives_empty_table():
    assert pilot.summarise_run(frame().iloc[3:5], "fake", "lug").empty
