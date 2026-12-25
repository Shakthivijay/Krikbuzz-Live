"""Real browser contract against an isolated simulator. Run with python ui_check.py."""

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright, expect


@contextmanager
def fixture():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "ui.db"
        env = dict(os.environ, DB=str(db), LLM_KEY="", REDIS_URL="", PRIMARY_URL="", VAPID_PRIVATE_KEY="")
        with subprocess.Popen([sys.executable, "test_contract.py", "--fixture"], cwd=root, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                port = int(process.stdout.readline())
                yield f"http://127.0.0.1:{port}", db
            finally:
                process.communicate(b"\n", timeout=12)


def check_playback(browser, url):
    """Drive a tab with a fixed stream so no simulator tick can race the checks."""
    sockets = []
    errors = []
    page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route_web_socket("**/ws*", sockets.append)
    page.clock.install()
    page.goto(url)
    q = page.locator
    expect(q("#status")).to_have_text("Live")
    page.clock.pause_at(page.evaluate("Date.now() + 500") / 1000)
    ball = page.evaluate("JSON.parse(localStorage.getItem('krik-demo-v3')).latest")

    def send(result):
        ball.update(seq=ball["seq"] + 1, result=result)
        sockets[-1].send(json.dumps(ball))

    for result, name in [("4", "four"), ("6", "six"), ("W", "wicket")]:
        send(result)
        expect(q("#moment")).to_have_attribute("data-event", name)
        expect(q(".event-title span")).to_have_text(name.title() + "!")
        layers = q(".event-art").evaluate("node => getComputedStyle(node).backgroundImage")
        assert f'url("{url}/{name}.webp")' in layers, layers
        assert q(".event-art").evaluate("node => getComputedStyle(node).animationName") == "none"
    page.evaluate("window.titleBefore = document.querySelector('.event-title')")
    sockets[-1].send(json.dumps(dict(type="commentary", seq=ball["seq"], text="Wicket!")))
    q('[data-lang="ta"]').click()
    assert page.evaluate("window.titleBefore === document.querySelector('.event-title')")
    send("1")
    expect(q("#moment")).to_be_hidden()
    q("#pace").click()
    q('[data-seconds="5"]').click()
    expect(q("#status")).to_have_text("Delayed")
    expect(q("#live-slot")).to_contain_text("Live match")
    send("4")
    send("6")
    expect(q("#lag")).to_contain_text("2 balls behind")
    page.clock.run_for(4999)
    expect(q("#moment")).to_be_hidden()
    page.clock.run_for(1)
    expect(q("#moment")).to_have_attribute("data-event", "four")
    expect(q("#lag")).to_contain_text("1 ball behind")
    q("#pace").click()
    q('[data-seconds="8"]').click()
    page.clock.run_for(4000)
    send("W")
    page.clock.run_for(4000)
    expect(q("#moment")).to_have_attribute("data-event", "six")
    q("#jump-live").click()
    expect(q("#status")).to_have_text("Live")
    expect(q("#moment")).to_have_attribute("data-event", "wicket")
    expect(q("#delay")).to_be_hidden()
    expect(q("#live-slot")).to_be_hidden()
    page.close()
    assert not errors, errors
    print("Browser passed: event banners, reduced motion, 5s and 8s playback, Go live")


def check(browser, url, db):
    expect.set_options(timeout=9000)
    errors = []
    context = browser.new_context(viewport={"width": 1440, "height": 920}, reduced_motion="reduce")
    page = context.new_page()
    # Simulate a speech transcript without requesting microphone permission.
    page.add_init_script("""
        window.station = {utterances: [], voices: ['en-IN','ta-IN','hi-IN']}
        Object.defineProperty(window, 'speechSynthesis', {value: {
            getVoices: () => station.voices.map(lang => ({lang})),
            speak: u => { station.utterances.push(u); queueMicrotask(() => u.onend()) },
            cancel: () => {}
        }})
        window.SpeechSynthesisUtterance = class {
            constructor(text) { this.text = text }
        }
        window.SpeechRecognition = class {
            start() {
                queueMicrotask(() => {
                    this.onresult({results: [[{transcript: 'Who is on strike?'}]]})
                    this.onend()
                })
            }
        }
    """)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda event: errors.append(event.text) if "Content Security Policy" in event.text else None)
    page.set_default_timeout(9000)
    page.goto(url)
    q = page.locator
    expect(q("#status")).to_have_text("Live")
    expect(q(".delivery").first).to_be_visible()
    page.evaluate("navigator.serviceWorker.ready.then(() => true)")
    # Run the actual push handler with a synthetic event, suppressing system UI.
    worker = context.service_workers[0]
    alert = worker.evaluate("""() => {
        let notification
        self.registration.showNotification = (title, options) => {
            notification = {title, ...options}
            return Promise.resolve()
        }
        const event = new PushEvent('push', {data: JSON.stringify({
            title: 'Wicket!', body: 'Arun out to Avi', seq: 14
        })})
        event.waitUntil = () => {}
        self.dispatchEvent(event)
        return notification
    }""")
    assert (alert["tag"], alert["body"]) == ("wicket-14", "Arun out to Avi")
    q("#voice").click()
    expect(q("#answer")).to_contain_text("on strike")
    q("#quick button").first.click()
    expect(q("#answer")).to_contain_text("Top scorer")
    q("#ask input").fill("Who will win?")
    q("#ask input").press("Enter")
    expect(q("#answer")).to_contain_text("can't answer")
    q("#clear-answer").click()
    q("#account").click()
    q("#toggle").click()
    q("#name").fill("Test Fan")
    q("#email").fill("fan@example.test")
    q("#password").fill("match-test")
    q("#submit-auth").click()
    expect(q("#account")).to_have_text("Test Fan")
    q('[data-bucket="0-5"]').click()
    expect(q("#picks .chosen")).to_contain_text("0–5")
    expect(q("#poll")).to_contain_text("1 pick")
    q("#chat input").fill("you idiot")
    q("#chat input").press("Enter")
    expect(q("#warning")).to_contain_text("respectful")
    q("#chat input").fill("Great shot!")
    q("#chat input").press("Enter")
    expect(q(".message")).to_have_count(1)
    page.reload()
    expect(q("#status")).to_have_text("Live")
    expect(q(".message")).to_have_count(1)
    q("a[href='#mine']").click()
    expect(q("#details")).to_contain_text("Picked 0–5")
    page.keyboard.press("Escape")

    # Switch live and historical commentary without changing the score cursor.
    # Classic commentary is selected by default; verify it first, then toggle Comedy on.
    q("#listen").click()
    for language, expected in [("ta", "ஸ்கோர்"), ("hi", "स्कोर"), ("en", "score")]:
        q(f'[data-lang="{language}"]').click()
        expect(q("#radio-caption")).to_have_attribute("lang", language)
        expect(q(".delivery .copy").first).to_have_attribute("lang", language)
        spoken = page.evaluate("station.utterances.at(-1)")
        assert spoken["lang"] == language + "-IN" and len(spoken["text"]) > 5, spoken
        assert expected.lower() in spoken["text"].lower() or any(
            s in spoken["text"] for s in ["வைடு", "वाइड", "Wide", "No run", "scoreless", "single"]
        ), spoken
    expect(q("#radio-call")).to_be_empty()
    expect(q("#punchline")).to_contain_text(re.compile(r"No run|scoreless|Wide", re.I))
    q("#comedy").click()
    expect(q("#radio-call")).not_to_be_empty()
    for language, alphabet in [("ta", "ட"), ("hi", "ड"), ("en", "Dot")]:
        q(f'[data-lang="{language}"]').click()
        spoken = page.evaluate("station.utterances.at(-1)")
        assert spoken["lang"] == language + "-IN" and len(spoken["text"]) > 5, spoken
        assert alphabet in spoken["text"] or any(s in spoken["text"] for s in ["வைடு", "वाइड", "Wide"]), spoken
    page.evaluate("station.voices = ['en-IN']")
    before = page.evaluate("station.utterances.length")
    q('[data-lang="ta"]').click()
    expect(q("#voice-note")).to_contain_text("Tamil voice is not available")
    assert page.evaluate("station.utterances.length") == before
    q("#listen").click()
    q("#comedy").click()
    expect(q("#radio-call")).to_be_empty()
    expect(q("#punchline")).to_contain_text("ஸ்கோர்")

    # Only test code promotes a fan. No HTTP role change endpoint exists.
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("UPDATE users SET role='admin'")

    def advance(n):
        token = page.evaluate("JSON.parse(sessionStorage.getItem('krik-session')).token")
        for _ in range(n):
            result = page.request.post(url + "/api/matches/demo/simulate", data={},
                                       headers={"Authorization": "Bearer " + token})
            assert result.ok, result.status

    q("#pause").click()
    advance(13)
    expect(q("#pause")).to_contain_text("new")
    q("#pause").click()
    expect(q("#leaders")).to_contain_text("10 pts")
    q("a[href='#ranks']").click()
    expect(q("#details")).to_contain_text("Test Fan")
    q("#close").click()
    q("a[href='#mine']").click()
    expect(q("#details")).to_contain_text("+10 pts")
    q("#close").click()
    q("#filter").select_option("wicket")
    expect(q("#deliveries")).to_contain_text("No wickets")
    q("#filter").select_option("all")
    q("[data-panel='analysis']").click()
    q("[data-over='1']").click()
    expect(q(".review .chip")).to_have_count(6)
    q("[data-panel='card']").click()
    expect(q("#stats table")).to_have_count(2)
    q("[data-side='2']").click()
    expect(q("#stats")).to_contain_text("yet to bat")
    q("[data-side='1']").click()
    q("#theme").click()
    for width in (320, 360, 390, 430, 768, 821, 960, 1200, 1440):
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        for selector in ("#scoreboard", ".radio-controls", "#stats", ".tabs", "#prediction", "#assistant", "#fans"):
            assert q(selector).evaluate("node => node.scrollWidth <= node.clientWidth + 1"), (selector, width)
    page.set_viewport_size({"width": 390, "height": 844})
    q("a[href='#fans']").click()
    expect(q("#chat input")).to_be_in_viewport()
    q("a[href='#assistant']").click()
    expect(q("#ask input")).to_be_in_viewport()
    q("nav a[href='#live']").click()
    expect(q("#score")).to_be_in_viewport()
    context.set_offline(True)
    expect(q("#status")).to_have_text("Offline")
    last = q("#overs").inner_text()
    page.reload()
    expect(q("#overs")).to_have_text(last)
    expect(q("#radio-caption")).to_have_attribute("lang", "ta")
    expect(q("#listen")).to_have_attribute("aria-pressed", "false")
    q('[data-lang="hi"]').click()
    expect(q(".delivery .copy").first).to_have_attribute("lang", "hi")
    expect(q("#picks button").first).to_be_disabled()
    q("[data-panel='card']").click()
    expect(q("#stats table")).to_have_count(2)
    expect(q("html")).to_have_attribute("data-theme", "light")
    advance(4)
    context.set_offline(False)
    expect(q("#status")).to_have_text("Live")
    expect(q("#overs")).not_to_have_text(last)
    q("#missed").click()
    assert q("#details .delivery").count() >= 4
    expect(q("#details .delivery .copy").first).to_have_attribute("lang", "hi")
    q("#close").click()
    q("#account").click()
    q("#details .primary").click()
    expect(q("#account")).to_have_text("Sign in")
    q("#account").click()
    q("#email").fill("fan@example.test")
    q("#password").fill("match-test")
    q("#submit-auth").click()
    expect(q("#account")).to_have_text("Test Fan")
    current = page.request.get(url + "/api/matches").json()["matches"][0]["latest"]
    advance(121 - current["legal"])
    expect(q("#innings")).to_have_text("2nd innings")
    q("[data-panel='analysis']").click()
    expect(q(".comparison svg")).to_be_visible()
    expect(q("#analysis .summary li")).to_have_count(3)
    q("[data-panel='card']").click()
    q("[data-side='1']").click()
    expect(q("#stats")).to_contain_text("20.0")
    q("[data-side='2']").click()
    expect(q("#stats table")).to_have_count(2)
    context.close()
    assert not errors, errors
    print("Browser passed: auth, predictions, chat, ranking, assistant, analysis, mobile, offline and replay")


if __name__ == "__main__":
    with fixture() as (url, db), sync_playwright() as playwright:
        channel = os.getenv("BROWSER_CHANNEL", "chrome" if sys.platform == "win32" else "chromium")
        browser = playwright.chromium.launch(channel=channel)
        try:
            check(browser, url, db)
            check_playback(browser, url)
        finally:
            browser.close()
