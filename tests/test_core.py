import pytest
from livecut import anchors, publish
from livecut.render import apply_fix, chunks, next_out, srt, tighten, to_out


def w(text, s, e):
    return {"w": text, "s": s, "e": e}


def test_find_tolerates_accents_and_typos():
    ws = [w("So,", 0, .3), w("Rivera,", .3, .6), w("the", .6, .7), w("operação", .7, 1), w("fortaleza", 1, 1.4)]
    i, j, r = anchors.find(ws, "operacao fortaleça")
    assert (i, j) == (3, 4) and r > .9


def test_find_respects_after_and_fails_below_ratio():
    ws = [w("dia", 0, 1), w("um", 1, 2), w("dia", 5, 6), w("um", 6, 7)]
    assert anchors.find(ws, "dia um", after=3)[0] == 2
    with pytest.raises(SystemExit):
        anchors.find(ws, "black sky")


def test_tighten_cuts_long_pauses_keeping_breath():
    parts = tighten(0, 10, [(2.0, 4.0), (6.0, 6.2)])
    assert parts[0] == (0, pytest.approx(2.15, abs=.04))
    assert parts[1][0] == pytest.approx(3.85, abs=.04) and parts[-1][1] == 10


def test_to_out_and_next_out_skip_cut_silence_and_teaser():
    tm = [(100, 110, 0, 0), (50, 60, 10, 1), (65, 70, 20, 1)]
    assert to_out(55, tm) == 15
    assert to_out(62, tm) is None and next_out(62, tm) == 20
    assert next_out(105, tm, skip_seg=0) is None  # só existe no teaser


def test_chunks_break_on_limit_gap_and_sentence():
    ws = [w("um", 0, .2), w("dois", .2, .4), w("três.", .4, .6), w("quatro", .6, .8), w("cinco", 2, 2.2)]
    assert [len(c) for c in chunks(ws, 3, 16)] == [3, 1, 1]


def test_apply_fix_keeps_punctuation():
    ws = apply_fix([w("Riviera,", 0, 1), w("nvidia.", 1, 2)], {"riviera": "Rivera", "NVIDIA": "NVIDIA"})
    assert [x["w"] for x in ws] == ["Rivera,", "NVIDIA."]


def test_srt_and_chapter_timestamps():
    assert "00:00:01,500 --> 00:00:02,000" in srt([w("oi", 1.5, 2)])
    assert publish.ts(75) == "1:15" and publish.ts(3725) == "1:02:05"
