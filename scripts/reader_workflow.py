"""Exercise the actual Library, Reader and Practice UI with synthetic books."""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from threading import Thread
import time
from urllib.request import urlopen

import uvicorn
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]


def wait(condition, label):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        result = condition()
        if result:
            return result
        time.sleep(.08)
    raise AssertionError(f"Timed out waiting for {label}")


def exercise(ws, base, directory):
    serial = 0
    if os.getenv("PAGEMIND_QA_SCREENSHOTS") == "1":
        print("Screenshots in tmp/" + directory.name, flush=True)

    def call(method, **params):
        nonlocal serial
        serial += 1
        ws.send(json.dumps(dict(id=serial, method=method, params=params)))
        while True:
            msg = json.loads(ws.recv(timeout=10))
            if msg.get("id") == serial:
                assert "error" not in msg, msg
                return msg["result"]

    def js(code):
        result = call("Runtime.evaluate", expression=code, returnByValue=True)
        assert "exceptionDetails" not in result, result
        return result["result"].get("value")

    def capture(name):
        if os.getenv("PAGEMIND_QA_SCREENSHOTS") == "1":
            time.sleep(.4)
            path = ROOT / "tmp" / directory.name / (name + ".png")
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(base64.b64decode(call("Page.captureScreenshot")["data"]))

    def until(code):
        wait(lambda: js("Boolean(" + code + ")"), code)

    def button(label):
        expr = "Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()===" + json.dumps(label) + ")"
        until(expr)
        js(expr + ".click()")

    def viewport(width):
        call("Emulation.setDeviceMetricsOverride", mobile=width < 600, width=width, height=844, deviceScaleFactor=1)
        time.sleep(.2)
        assert js("document.documentElement.scrollWidth <= innerWidth"), f"Overflow at {width}px"

    def upload(name):
        until("document.querySelector('input[type=file]:enabled')")
        root = call("DOM.getDocument")["root"]
        node = call("DOM.querySelector", nodeId=root["nodeId"], selector="input[type=file]")
        call("DOM.setFileInputFiles", nodeId=node["nodeId"], files=[str(directory / name)])

    def type_into(selector, value):
        js("document.querySelector(" + json.dumps(selector) + ").focus()")
        call("Input.insertText", text=value)

    call("Page.navigate", url=base)
    until("document.querySelectorAll('input[type=file]').length === 2")
    viewport(390)
    upload("invalid.pdf")
    until("document.querySelector('[role=alert]')?.innerText.includes('PDF')")
    upload("demo.epub")
    until("document.querySelector('article p')?.textContent.includes('break the ice')")
    assert not js("document.querySelector('.pmModes').innerText.includes('PDF')")
    js("""(() => {
      const text = document.querySelector('article p').firstChild
      const i = text.data.indexOf('break the ice')
      getSelection().setBaseAndExtent(text,i,text,i+13)
      document.dispatchEvent(new MouseEvent('mouseup'))
    })()""")
    capture("selection")
    button("Save phrase")
    until("localStorage.getItem('pm_active')?.includes('break the ice')")
    button("Find")
    type_into(".pmFind input", "CAFÉ")
    js("document.querySelector('.pmFind form').requestSubmit()")
    until("document.querySelectorAll('.pmFind article').length===2")
    capture("find")
    js("document.querySelectorAll('.pmFind article')[1].querySelector('button').click()")
    capture("target")
    until("document.querySelector('[data-jump-target] [data-para-index=\"60\"]')")
    time.sleep(.5)
    y = js("document.querySelector('[data-para-index=\"60\"]').getBoundingClientRect().top")
    assert 40 < y < 650, y
    assert js("document.querySelector('article').parentElement.scrollWidth <= document.querySelector('article').parentElement.clientWidth")
    until("JSON.parse(localStorage.getItem('pm_scroll_1_1'))?.paraIndex === 60")
    call("Page.reload")
    until("document.querySelector('[data-para-index=\"60\"]')")
    time.sleep(.4)
    assert js("document.querySelector('[data-para-index=\"60\"]').getBoundingClientRect().top < 650")
    print("OK: bad PDF recovery, EPUB capture, accented search and second identical paragraph")
    button("← Library")
    button("Practice")
    until("document.body.innerText.includes('_____')")
    viewport(320)
    capture("small")
    viewport(1280)
    capture("practice")
    button("Reveal phrase")
    type_into("textarea", "I asked about the train to break the ice.")
    button("I used it in conversation")
    until("document.body.innerText.includes('All caught up')")
    call("Page.reload")
    until("document.querySelector('main nav')")
    button("Practice")
    until("document.body.innerText.includes('All caught up')")
    js("document.querySelector('summary').click()")
    assert js("document.body.innerText.includes('I asked about the train')")
    button("Books")
    viewport(390)
    capture("mobile")
    button("Edit details")
    until("document.querySelector('dialog[open]')")
    call("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
    until("!document.querySelector('dialog[open]')")
    print("OK: phrase recall, example persistence, dialog Escape, 320/390/1280px layouts")
    upload("demo.pdf")
    until("document.querySelector('article p')")
    button("PDF")
    until("document.querySelector('.pmSheets canvas')")
    button("Next →")
    until("document.querySelector('[data-pdf-page=\"2\"] canvas')")
    until("document.querySelector('[data-pdf-page=\"2\"] .textLayer span')?.firstChild?.data?.includes('moment')")
    until("!document.querySelector('.pmTurn')")
    until("document.querySelector('.textLayer span')?.firstChild?.data?.includes('moment')")
    js("window.qaSpan = document.querySelector('.textLayer span'); true")
    time.sleep(.4)
    assert js("window.qaSpan.isConnected"), "PDF text layer did not settle after the page turn"
    js("""(() => {
      const text = document.querySelector('.textLayer span').firstChild
      const i = text.data.indexOf('moment')
      getSelection().setBaseAndExtent(text,i,text,i+6)
      document.dispatchEvent(new MouseEvent('mouseup'))
    })()""")
    assert js("getSelection().toString()") == "moment"
    button("Save phrase")
    until("JSON.parse(localStorage.getItem('pm_active'))[0]?.label === 'moment'")
    assert js("Number(JSON.parse(localStorage.getItem('pm_active'))[0].page) === 2")
    button("← Library")
    until("document.querySelector('main article')")
    viewport(1280)
    capture("library")
    until("document.body.innerText.includes('PDF page 2 of 2')")
    button("Continue Reading")
    until("document.querySelector('[data-pdf-page=\"2\"] canvas')")
    js("document.querySelector('[aria-label=\"Toggle chapter list\"]').click()")
    js("document.querySelector('[aria-label=\"Close chapter list\"]').click()")
    until("document.querySelector('[data-pdf-page=\"2\"] canvas')")
    button("Reader")
    until("document.querySelector('article p')")
    button("← Library")
    until("document.querySelector('main nav')")
    for theme in ("Dark", "Sepia", "Light"):
        js("document.querySelector('[aria-label=\"" + theme + " theme\"]').click()")
        until("document.documentElement.dataset.theme === '" + theme.lower() + "'")
        if theme == "Dark":
            capture("dark")
    js("localStorage.setItem('pm_active','invalid');localStorage.setItem('pm_bench','invalid')")
    call("Page.reload")
    until("document.querySelector('main nav')")
    button("Activity")
    until("document.body.innerText.includes('No attempts yet')")
    button("Practice")
    until("document.body.innerText.includes('No data was replaced')")
    assert js("localStorage.getItem('pm_active')==='invalid'")
    print("OK: PDF page navigation and malformed local data recovery")


def main():
    directory = Path.cwd()
    if os.environ.get("DB_PATH") != str(directory / "qa.db") or directory == ROOT:
        raise SystemExit("Use python scripts/agent.py test workflow")
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/tests")]
    from test_api import app, fitz, sample_epub, main as api
    assert api.database.DB_PATH == str(directory / "qa.db")
    assert Path(api.STORAGE_PATH) == directory / "storage"
    text = "".join("<p>Meet at the café.</p>" if i in (1, 60) else
                   f"<p>Conversation {i}. Listen carefully and give the other person time to reply.</p>"
                   for i in range(1, 95))
    (directory / "demo.epub").write_bytes(sample_epub(
        chapter=f"<html><body><h1>First meetings</h1><p>One question can break the ice at a new school.</p>{text}</body></html>"))
    (directory / "invalid.pdf").write_bytes(b"broken")
    with fitz.open() as doc:
        doc.set_metadata({"title": "A Field Guide to Listening", "author": "Anita Rao"})
        for line in ("A short walk can help us think together.", "Give the other person a moment to reflect."):
            doc.new_page().insert_text((72, 100), line)
        doc.save(str(directory / "demo.pdf"))

    chrome = next((p for p in (os.getenv("CHROME_PATH"), shutil.which("chromium"), shutil.which("google-chrome"),
                   r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                   r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if p and Path(p).is_file()), None)
    assert chrome, "Set CHROME_PATH to Chrome or Chromium"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        dist = directory / "dist"
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        subprocess.run([npm, "run", "build", "--", "--outDir", str(dist)], check=True,
                       env=dict(os.environ, VITE_API_BASE_URL=base), cwd=ROOT / "frontend")
        app.mount("/assets", StaticFiles(directory=dist / "assets"))

        @app.get("/")
        @app.get("/read/{book}")
        def index():
            return FileResponse(dist / "index.html")

        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        wait(lambda: server.started, "disposable backend")
        profile = directory / "chrome"
        process = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-first-run",
            "--remote-debugging-port=0", "--user-data-dir=" + str(profile),
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "about:blank"])
        try:
            port_file = profile / "DevToolsActivePort"
            wait(port_file.is_file, "Chrome startup")
            port = port_file.read_text().splitlines()[0]
            with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                tab = next(t for t in json.load(response) if t["type"] == "page")
            with connect(tab["webSocketDebuggerUrl"], max_size=8_000_000) as ws:
                exercise(ws, base, directory)
                ws.send(json.dumps({"id": 0, "method": "Browser.close"}))
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
