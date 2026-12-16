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
    page.click("#momoProfile")
    assert page.locator(".cards strong").first.inner_text() != "0"
    assert page.input_value("#frequency") == "normal"
    page.select_option("#frequency", "often")
    page.click("#close")
    page.click('[data-color="white"]')
    page.click("#start")
    page.wait_for_selector('.speech[data-event="start"]')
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
    assert page.evaluate("""async () => {
      const {Speaker, situation} = await import('/static/js/momo.js');
      const speaker = new Speaker(), texts = {normal:['A','B'],win:['C']};
      const game = {history:[{san:'Qxe4'}],color:'black',advantage:4};
      const pick = (when,mode='normal',chance=0) =>
        speaker.pick('normal',texts,mode,when,()=>chance);
      return pick(0,'off')==='' && pick(0)==='A' && pick(2000)==='' &&
        pick(10000)==='B' && pick(40000,'rare',.2)==='' && pick(40000,'often',.2)==='A' &&
        speaker.pick('win',texts,'rare',40001)==='C' &&
        situation(game,true)==='capture' && situation(game,false)==='loss' &&
        situation({...game,check:'e8'},true)==='check' &&
        situation({...game,check:'e1'},false)==='checked' &&
        situation({...game,blunder:true},true)==='blunder' &&
        situation({...game,result:'0-1',blunder:true},true)==='lose' &&
        situation({...game,result:'1/2-1/2'},true)==='draw' &&
        situation({...game,history:[{san:'e4'}]},true)==='ahead';
    }""")
    print("Momo profile, both sides, speech, events, priority and cooldown OK")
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
