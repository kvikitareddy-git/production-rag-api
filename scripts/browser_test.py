"""Exercise the built React app against FastAPI using a temporary, empty database."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from time import sleep
from urllib.request import build_opener, ProxyHandler

from playwright.sync_api import sync_playwright, expect
import pymupdf


def check(base, demo=False):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"),
            headless=True,
            args=["--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(60000 if demo else 12000)
        if demo:
            expect.set_options(timeout=60000)

        def button(text):
            return page.get_by_role("button", name=text, exact=True)

        def picture(name):
            if os.getenv("FOLIO_UI_REVIEW"):
                page.evaluate("document.fonts.ready")
                page.screenshot(path=os.getenv("FOLIO_UI_REVIEW") + "/" + name + ".png")

        def submit(question):
            editor = page.get_by_role("textbox", name="Ask a question")
            editor.fill(question)
            editor.press("Enter")

        page.goto(base)
        status = "On device" if demo else "API online"
        expect(page.get_by_text(status)).to_be_visible()
        picture("home")
        page.set_viewport_size({"width": 390, "height": 844})
        picture("mobile")
        page.set_viewport_size({"width": 1440, "height": 900})
        page.get_by_text("When are travel receipts due?").click()
        expect(page.locator(".answer p")).to_contain_text("14 calendar days")
        if demo:
            expect(page.get_by_text("Models unavailable.", exact=False)).to_have_count(0)
        picture("answer")
        button("Travel Handbook.pdf · p. 1").click()
        expect(page.locator("mark")).to_contain_text("14 calendar days")
        picture("evidence")
        button("Close").click()
        button("Helpful").click()
        expect(button("Helpful")).to_have_attribute("aria-pressed", "true")
        submit("When are travel receipts due?")
        expect(page.locator(".actions").last).to_contain_text("Cached")
        page.get_by_text("Analytics", exact=True).click()
        expect(page.locator(".stats")).to_contain_text("50%")
        picture("analytics")
        page.get_by_text("Evaluation", exact=True).click()
        expect(page.locator("table")).to_contain_text("MRR")
        button("112 tokens").click()
        expect(button("112 tokens")).to_have_attribute("aria-pressed", "true")
        picture("evaluation")
        page.locator("nav button").first.click()
        expect(page.locator(".doc")).to_have_count(3)
        with pymupdf.open() as doc:
            doc.new_page().insert_text((40, 40), "Observatory")
            doc.new_page().insert_text(
                (40, 40), "The telescope opens at noon on Friday."
            )
            raw = doc.tobytes()
        page.locator("input[type=file]").set_input_files(
            {"name": "visitor.pdf", "mimeType": "application/pdf", "buffer": raw}
        )
        expect(page.locator(".doc")).to_have_count(4, timeout=30000)
        picture("documents")
        page.get_by_text("visitor.pdf", exact=True).click()
        submit("When does the telescope open?")
        expect(page.locator(".answer p")).to_contain_text("noon")
        expect(button("visitor.pdf · p. 2")).to_be_visible()
        page.set_viewport_size({"width": 360, "height": 800})
        picture("phonechat")
        submit("Who is the mayor of Rome?")
        expect(page.locator(".answer p").last).to_contain_text("I don't know")
        button("Toggle sidebar").click()
        page.locator("nav button").first.click()
        button("Remove visitor.pdf").click()
        button("Remove PDF").click()
        expect(page.locator(".doc")).to_have_count(3)
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()
        print("Desktop and mobile browser checks passed.")


if __name__ == "__main__":
    if demo_url := os.getenv("FOLIO_DEMO_URL"):
        check(demo_url, demo=True)
        sys.exit(0)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as tmp:
        base = f"http://127.0.0.1:{port}"
        env = {
            **os.environ,
            "RAG_DB": str(Path(tmp) / "ui.db"),
            "RAG_API_KEY": "",
            "LLM_URL": "",
            "REDIS_URL": "",
        }
        server = subprocess.Popen(
            [
                os.getenv("TEST_PYTHON", sys.executable),
                "-m",
                "uvicorn",
                "rag.api:app",
                "--port",
                str(port),
            ],
            env=env,
        )
        try:
            for _ in range(300):
                try:
                    with build_opener(ProxyHandler({})).open(
                        base + "/healthz", timeout=2
                    ):
                        break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError("Test server stopped")
                    sleep(0.1)
            check(base)
        finally:
            server.terminate()
            server.wait(timeout=15)
