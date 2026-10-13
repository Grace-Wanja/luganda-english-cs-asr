import pandas as pd
from cs_asr.evaluate import normalize, stratified_wer


def test_normalize():
    assert normalize("Ndi mu Office, nga nkola report!") == "ndi mu office nga nkola report"


def test_wer_matches_hand_calculation():
    # reference has 6 words, hypothesis gets 2 wrong -> 2/6
    df = pd.DataFrame({
        "reference": ["ndi mu office nga nkola report"],
        "hypothesis": ["ndi mu offices nga nkola rapoti"],
        "utt_type": ["mixed"],
    })
    out = stratified_wer(df).set_index("group")
    assert abs(out.loc["mixed", "wer"] - 2 / 6) < 1e-9
    assert abs(out.loc["all", "wer"] - 2 / 6) < 1e-9


def test_groups_are_scored_separately():
    df = pd.DataFrame({
        "reference": ["a b c d", "x y"],
        "hypothesis": ["a b c d", "x z"],
        "utt_type": ["luganda", "english"],
    })
    out = stratified_wer(df).set_index("group")
    assert out.loc["luganda", "wer"] == 0
    assert out.loc["english", "wer"] == 0.5


def test_empty_reference_is_dropped_not_crashed():
    df = pd.DataFrame({"reference": ["", "a b"], "hypothesis": ["x", "a b"],
                       "utt_type": ["luganda", "luganda"]})
    assert stratified_wer(df).set_index("group").loc["all", "n_utts"] == 1


def test_curly_apostrophe_is_not_a_word_break():
    assert normalize("obw\u2019e") == "obw'e"


def test_cer_and_loose_cer():
    # "mu mugga" vs "mumugga": one missing space.
    df = pd.DataFrame({"reference": ["mu mugga"], "hypothesis": ["mumugga"],
                       "utt_type": ["luganda"]})
    out = stratified_wer(df).set_index("group")
    assert abs(out.loc["all", "cer"] - 1 / 8) < 1e-9     # 1 deletion / 8 chars
    assert out.loc["all", "cer_loose"] == 0              # spacing ignored
    assert out.loc["all", "wer"] == 1.0                  # but WER sees 2 words wrong


def test_report_summarise_and_mistakes(tmp_path):
    import pandas as pd
    from cs_asr.report import summarise, show_mistakes
    p = tmp_path / "run.csv"
    pd.DataFrame({
        "id": [1, 2],
        "reference": ["ekkooti kya mugaso", "buli omu"],
        "hypothesis": ["ekooti kya mugaso", "buli omu"],
        "utt_type": ["luganda", "luganda"],
    }).to_csv(p, index=False)
    s = summarise({"demo": str(p)}).iloc[0]
    assert s["utts"] == 2 and s["words"] == 5
    assert abs(s["wer"] - 1 / 5) < 1e-9          # one word wrong out of 5
    assert s["wer_no_double_letters"] == 0       # only letter length differed
    assert s["exact_sentences"] == "1/2"
    assert list(show_mistakes(str(p))["id"]) == [1]
