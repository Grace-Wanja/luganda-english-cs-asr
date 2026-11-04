"""Drives the web page in a real browser against the API's fake backend.

Skipped unless Playwright with a browser is installed (pip install playwright) and the API
module exists. Uses Chromium's fake microphone, so no real audio is involved.
"""
import functools
import http.server
import math
import os
import socketserver
import struct
import threading
import wave
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
pytest.importorskip("cs_asr.api")
sync_api = pytest.importorskip("playwright.sync_api")

import uvicorn  # noqa: E402

from cs_asr import api  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "web"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def servers():
    server = uvicorn.Server(uvicorn.Config(api.create_app(fake=True), port=7861, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    handler = functools.partial(Quiet, directory=str(WEB))
    socketserver.TCPServer.allow_reuse_address = True
    static = socketserver.TCPServer(("127.0.0.1", 7862), handler)
    threading.Thread(target=static.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:7862/?api=http://127.0.0.1:7861"
    server.should_exit = True
    static.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_PATH") or None,  # optional: a Chromium you already have
                args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
        except Exception as exc:  # no browser installed
            pytest.skip(f"no browser: {exc}")
        yield b
        b.close()


@pytest.fixture
def tone(tmp_path):
    path = tmp_path / "tone.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"".join(
            struct.pack("<h", int(9000 * math.sin(2 * math.pi * 220 * t / 44100))) for t in range(44100 * 3)))
    return path


def open_page(browser, url, **kw):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, permissions=["microphone"], **kw)
    page = ctx.new_page()
    page.goto(url + "#/try")
    page.wait_for_function("document.getElementById('service').dataset.state === 'ready'", timeout=15000)
    return page


def waveform_pixels(page) -> int:
    """How many canvas pixels are drawn in the waveform colour (not the resting line)."""
    return page.evaluate("""() => {
        const c = document.getElementById('wave'), g = c.getContext('2d');
        const d = g.getImageData(0, 0, c.width, c.height).data;
        // the waveform colour is whatever the page's accent is, so read it instead of hard-coding it
        const probe = document.createElement('canvas').getContext('2d');
        probe.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
        probe.fillRect(0, 0, 1, 1);
        const [ar, ag, ab] = probe.getImageData(0, 0, 1, 1).data;
        let n = 0;
        for (let i = 0; i < d.length; i += 4) {
            if (d[i + 3] > 200 && Math.abs(d[i] - ar) < 12 && Math.abs(d[i + 1] - ag) < 12 && Math.abs(d[i + 2] - ab) < 12) n++;
        }
        return n;
    }""")


def test_upload_shows_transcript_and_waveform(browser, servers, tone):
    page = open_page(browser, servers)
    assert page.is_visible("#test-mode")  # the fake backend must be labelled as test mode
    page.set_input_files("#file", str(tone))
    page.wait_for_selector(".transcript:not(.pending)", timeout=20000)
    assert "fake transcript" in page.inner_text(".transcript")
    assert waveform_pixels(page) > 0
    page.set_viewport_size({"width": 600, "height": 700})  # a resize must not wipe the waveform
    page.wait_for_timeout(200)
    assert waveform_pixels(page) > 0


def test_recording_with_the_fake_microphone(browser, servers):
    page = open_page(browser, servers)
    page.click("#record")
    page.wait_for_timeout(1500)
    assert page.get_attribute("#record", "aria-pressed") == "true"
    page.click("#record")
    page.wait_for_selector(".transcript:not(.pending)", timeout=20000)
    assert ", lug]" in page.inner_text(".transcript")


def test_compare_both_with_auto_skips_mms(browser, servers, tone):
    page = open_page(browser, servers)
    page.select_option("#model", "both")
    page.click('label:has(input[value="auto"])')
    page.set_input_files("#file", str(tone))
    page.wait_for_function(
        "document.querySelectorAll('.result').length === 2 && !document.querySelector('.transcript.pending')",
        timeout=20000)
    cards = page.eval_on_selector_all(".result", "els => els.map(e => e.innerText)")
    assert "no auto-detect" in cards[0] and "fake transcript" in cards[1]


def test_mms_alone_disables_auto_detect(browser, servers):
    page = open_page(browser, servers)
    page.select_option("#model", "mms")
    assert page.is_disabled('input[value="auto"]')


def test_unreachable_service_is_reported(browser, servers):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(servers.split("?")[0] + "?api=http://127.0.0.1:1")
    page.wait_for_function("document.getElementById('service').textContent.includes('Waking up')", timeout=15000)


def open_view(browser, servers, view, wait):
    """Open a page that needs no service (no ?api=): the saved-results pages."""
    page = browser.new_context(viewport={"width": 1100, "height": 800}).new_page()
    page.goto(servers.split("?")[0] + f"#/{view}")
    page.wait_for_selector(wait, timeout=10000)
    return page


def test_overview_marks_the_real_example(browser, servers):
    page = open_view(browser, servers, "overview", "#hero-proof .w.wrong")
    text = page.inner_text("#hero-proof")
    assert "west nile press association" in text.lower()
    assert page.locator("#hero-proof mark.en").count() >= 1  # the English words are highlighted
    assert page.locator("#hero-proof .lines dt").count() == 3  # reference + two models


def test_errors_page_filters_and_pages(browser, servers):
    page = open_view(browser, servers, "errors", "#errors-list .clip")
    assert page.locator("#errors-list .clip").count() == 20  # first page only
    assert "of" in page.inner_text("#errors-count")
    page.select_option("#errors-filter", "clean")
    page.wait_for_function("document.getElementById('errors-count').textContent.includes('Showing')")
    assert page.locator("#errors-list .w.wrong, #errors-list .w.missed, #errors-list .w.extra").count() == 0
    page.select_option("#errors-filter", "any")
    page.click("#errors-more")
    assert page.locator("#errors-list .clip").count() == 40


def test_results_page_shows_the_baselines(browser, servers):
    page = open_view(browser, servers, "results", "#results-bars .row-bar")
    text = page.inner_text("#results-bars")
    assert "39.9%" in text and "20.9%" in text and "13.3%" in text
    assert page.locator("#results-table tbody tr").count() == 3


def test_navigation_switches_pages(browser, servers):
    page = open_view(browser, servers, "overview", "#hero-proof")
    page.click('nav a[data-nav="results"]')
    page.wait_for_selector("#h-results", state="visible")
    assert not page.is_visible("#h-overview")
    assert page.get_attribute('nav a[data-nav="results"]', "aria-current") == "page"
    page.goto(servers.split("?")[0] + "#/nonsense")  # an unknown address falls back to the overview
    page.wait_for_selector("#h-overview", state="visible")


def test_overview_tour_is_interactive(browser, servers):
    page = open_view(browser, servers, "overview", "#hero-proof .w.wrong")
    assert page.get_attribute("#hero-proof", "data-marks") == "off"  # marks wait until asked for
    page.click("#marks-toggle")
    assert page.get_attribute("#hero-proof", "data-marks") == "on"
    assert page.get_attribute("#marks-toggle", "aria-pressed") == "true"
    # the three steps of "How we test" show one panel at a time
    assert page.is_visible("#panel-listen") and not page.is_visible("#panel-hear")
    page.click("#tab-hear")
    assert page.is_visible("#panel-hear") and not page.is_visible("#panel-listen")
    page.click("[data-tab-next='compare']")
    assert page.is_visible("#panel-compare")
    # "Start the tour" scrolls to chapter 1 but must not change the address (the address picks the page)
    page.click("a.button[href='#ch-example']")
    page.wait_for_timeout(800)
    assert "ch-example" not in page.evaluate("location.hash")
    assert page.is_visible("#h-overview") is True
    assert page.evaluate("document.getElementById('ch-example').getBoundingClientRect().top") < 400
    # the saved numbers end on their real values
    page.evaluate("document.getElementById('glance').scrollIntoView()")
    page.wait_for_timeout(1400)
    assert "20.9%" in page.inner_text("#glance") and "13.3%" in page.inner_text("#glance")


def test_pages_lead_to_the_next_page(browser, servers):
    page = open_view(browser, servers, "results", "#results-bars .row-bar")
    page.click("section[data-view='results'] .next-card")
    page.wait_for_selector("#h-errors", state="visible")

def test_slow_first_clip_explains_the_wait(browser, servers, tone):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    ctx.add_init_script("window.__csasrSlowMs = 300")
    page = ctx.new_page()

    def slow(route):
        page.wait_for_timeout(1500)  # stands in for a model download
        route.continue_()

    page.route("**/transcribe", slow)
    page.goto(servers + "#/try")
    page.wait_for_function("document.getElementById('service').dataset.state === 'ready'", timeout=15000)
    page.set_input_files("#file", str(tone))
    page.wait_for_function("document.querySelector('.transcript.pending')?.textContent.includes('first clip')", timeout=5000)
    page.wait_for_selector(".transcript:not(.pending)", timeout=20000)
    assert "fake transcript" in page.inner_text(".transcript")


def test_check_box_marks_a_wrong_word(browser, servers, tone):
    page = open_page(browser, servers)
    assert not page.is_visible("#check")  # nothing to check until a transcript exists
    page.set_input_files("#file", str(tone))
    page.wait_for_selector(".transcript:not(.pending)", timeout=20000)
    page.wait_for_selector("#check", state="visible")
    # the fake backend writes "[fake transcript, 3.0 s, lug]": six words once punctuation is gone
    page.fill("#check-text", "Fake transcript 3.0 s zzz")
    page.click("#check-form button")
    page.wait_for_selector("#check-out .lines")
    assert page.locator("#check-out .w.wrong").count() >= 1
    assert "16.7% wrong" in page.inner_text("#check-out")  # 1 of 6 words


def test_check_box_all_right_has_no_marks(browser, servers, tone):
    page = open_page(browser, servers)
    page.set_input_files("#file", str(tone))
    page.wait_for_selector("#check", state="visible", timeout=20000)
    page.fill("#check-text", "fake transcript 3 0 s lug")
    page.click("#check-form button")
    page.wait_for_selector("#check-out .lines")
    assert "all words right" in page.inner_text("#check-out")
    assert page.locator("#check-out .lines .w.wrong, #check-out .lines .w.missed, #check-out .lines .w.extra").count() == 0
