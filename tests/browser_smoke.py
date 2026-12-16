"""Optional browser test. Run from project root with python -m tests.browser_smoke."""
import logging
import tempfile
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from chess_app import create_app
from chess_app.database import db


def exercise(browser, url, app):
    errors = []
    page = browser.new_page(viewport={"width": 1440, "height": 900}, has_touch=True)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("response", lambda r: errors.append(r.url) if r.url.startswith(url) and r.status >= 400 else None)
    page.set_default_timeout(8000)
    page.set_default_navigation_timeout(60000)
    page.add_init_script("""{
      window.clockTickerCount = 0;
      window.pieceFlights = [];
      const interval = window.setInterval;
      window.setInterval = (fn, delay, ...args) => {
        if (delay === 80) window.clockTickerCount++;
        return interval(fn, delay, ...args);
      };
      const animate = Element.prototype.animate;
      Element.prototype.animate = function(...args) {
        const key = this.closest('.square')?.dataset.square;
        if (key) window.pieceFlights.push(key);
        return animate.apply(this,args);
      };
    }""")
    page.emulate_media(reduced_motion="no-preference")

    def square(key):
        return page.locator(f'[data-square="{key}"]')

    def ready():
        page.wait_for_selector("#undo:enabled, #resign:enabled")

    def moves(count):
        page.wait_for_function("n => document.querySelectorAll('#history button').length === n", arg=count)
        ready()

    page.goto(url)
    page.wait_for_selector('#start:enabled')
    assert page.locator(".square").count() == 64
    page.click("#start")
    ready()
    square("e2").click()
    assert page.locator(".target").count() == 2
    square("e4").click()
    moves(2)
    assert page.locator("#history button").first.inner_text() == "e4"
    page.reload()
    moves(2)
    page.click("#first")
    page.wait_for_selector("#last:enabled")
    assert square("e2").locator("img").count() == 1
    page.click("#last")
    page.click("#undo")
    moves(0)
    square("d2").drag_to(square("d4"))
    moves(2)
    assert page.locator("#history button").first.inner_text() == "d4"
    page.click("#restart")
    page.click("#content .primary")
    moves(0)
    page.click("#flip")
    assert page.locator(".square").first.get_attribute("data-square") == "h1"
    print("Click, AI, reload, history, undo, drag, restart, flip OK")

    with app.app_context(), db() as conn:
        conn.execute("UPDATE games SET initial=? WHERE active=1", ("7k/P7/8/8/8/8/8/K7 w - - 0 1",))
    page.reload()
    ready()
    square("a7").tap()
    square("a8").tap()
    page.click('[aria-label="Springer"]')
    page.wait_for_selector("#heading:text('Remis')")
    assert square("a8").locator("img").get_attribute("src").endswith("wn.svg")
    page.click("#close")
    page.click("#new")
    page.click('[data-color="black"]')
    page.click("#start")
    moves(1)
    assert page.locator(".square").first.get_attribute("data-square") == "h1"
    page.click("#resign")
    page.click("#content .primary")
    page.wait_for_selector("#heading:text('Nova gewinnt')")
    page.click("#close")
    page.click("#archive")
    page.locator(".entry").first.click()
    page.wait_for_selector("#back:enabled")
    with page.expect_download() as downloaded:
        page.click("#download")
    assert downloaded.value.suggested_filename.endswith(".pgn")
    page.click("#back")
    print("Touch, promotion, draw, AI starts, resignation, archive, PGN export OK")

    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#profiles")
    page.click("#content .primary")
    page.fill("form input", "Anna")
    page.click("form button")
    page.click(".entry")
    page.locator("input[type=file]").set_input_files({
        "name": "example.pgn", "mimeType": "application/x-chess-pgn",
        "buffer": b'[White "Anna"]\n[Black "Bob"]\n\n1. e4 e5 1-0\n'})
    page.click("#content .primary")
    page.wait_for_selector("#content p:text('Trainingsbeispiele')")
    page.click("#close")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#new")
    page.click("#chooseMomo")
    assert page.input_value("#momoDifficulty") == "2"
    page.select_option("#momoDifficulty", "3")
    page.select_option("#preset", "3+2")
    page.click("#momoProfile")
    assert page.locator(".cards strong").first.inner_text() != "0"
    assert page.input_value("#frequency") == "normal"
    page.select_option("#frequency", "often")
    page.click("#close")
    page.click('[data-color="white"]')
    page.click("#start")
    page.wait_for_selector('.speech[data-event="start"]')
    assert page.locator(".clock.running").count() == 1
    assert page.locator("#bottom .clock.running").count() == 1
    assert page.evaluate("window.clockTickerCount") == 1
    assert page.locator(".speech").count() == 1
    assert page.evaluate("""() => document.querySelector('.speech').getBoundingClientRect().bottom
      <= document.getElementById('board').getBoundingClientRect().top""")
    page.click("#liveMomo")
    page.select_option("#frequency", "off")
    assert not page.locator(".speech:visible").count()
    page.select_option("#frequency", "often")
    page.click("#close")
    square("e2").tap()
    square("e4").tap()
    moves(2)
    assert page.locator("#top strong").inner_text() == "Momo"
    page.click("#resign")
    page.click("#content .primary")
    page.wait_for_selector('#content .speech[data-event="win"]')
    page.click("#close")
    page.click("#new")
    page.click("#momoProfile")
    assert page.input_value("#frequency") == "often"
    page.select_option("#frequency", "off")
    page.click("#close")
    page.click('[data-color="black"]')
    page.click("#start")
    moves(1)
    assert not page.locator(".speech:visible").count()
    assert page.evaluate(Path(__file__).with_name("dialogue_checks.js").read_text(encoding="utf8"))
    print("Momo profile, both sides, speech, events, priority and cooldown OK")
    page.reload()
    moves(1)
    page.click("#new")
    assert page.input_value("#momoDifficulty") == "3" and page.input_value("#preset") == "3+2"
    page.click("#chooseNova")
    page.click('[data-color="white"]')
    page.select_option("#preset","none")
    page.click("#start")
    page.click("#content .primary")
    moves(0)
    assert page.locator(".clock.unlimited").count() == 2
    with app.app_context(), db() as conn:
        conn.execute("UPDATE games SET initial=? WHERE active=1", ("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1",))
    page.reload()
    ready()
    square("e1").click()
    for key in ("g1","c1"):
        assert "target" in square(key).get_attribute("class")
    square("g1").click()
    moves(2)
    assert page.locator("#history button").first.inner_text() == "O-O"
    assert page.evaluate("window.pieceFlights.slice(0,2)") == ["g1","f1"]
    page.click("#undo")
    moves(0)
    square("e1").drag_to(square("c1"))
    moves(2)
    assert page.locator("#history button").first.inner_text() == "O-O-O"
    assert page.evaluate("window.pieceFlights.includes('c1') && window.pieceFlights.includes('d1')")
    page.click("#undo")
    moves(0)
    square("e1").drag_to(square("h1"))
    moves(2)
    assert square("f1").locator("img").get_attribute("src").endswith("wr.svg")
    page.click("#new")
    page.select_option("#preset","custom")
    page.fill("#minutes","0.05")
    page.fill("#increment","0")
    page.click("#start")
    page.click("#content .primary")
    page.wait_for_selector("#bottom .clock.urgent")
    assert page.evaluate("window.clockTickerCount") == 1
    page.wait_for_selector("#content p:text('Zeitüberschreitung')")
    assert page.locator(".clock.running").count() == 0
    assert page.locator("#bottom .clock").inner_text() == "0:00.0"
    print("Clock persistence, timeout, click and drag castling OK")
    assert not errors, errors
    print("Mobile layout, profiles and import OK, no JS or local HTTP errors")


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        app = create_app(dict(DATABASE=Path(temp) / "smoke.sqlite"))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="msedge", headless=True)
        try:
            exercise(browser, f"http://127.0.0.1:{server.server_port}", app)
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
