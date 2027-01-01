"""A headless Chromium driven over its debugging protocol. scripts/diagrams.py uses it to draw the Mermaid diagrams."""
import base64
import json
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from websockets.sync.client import connect


class Browser:
    def __init__(self, port, output):
        self.output, self.errors, self.number = Path(output), [], 0
        self.output.mkdir(parents=True, exist_ok=True)
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.process = subprocess.Popen(["/usr/bin/chromium-headless-shell", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", f"--user-data-dir={self.folder.name}",
            f"--remote-debugging-port={port}", "--remote-allow-origins=*", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(60):
            try:
                target = next(t for t in requests.get(f"http://127.0.0.1:{port}/json", timeout=2).json() if t["type"] == "page")
                break
            except (requests.RequestException, StopIteration):
                time.sleep(.25)
        self.socket = connect(target["webSocketDebuggerUrl"], max_size=None, proxy=None)
        for method in ("Page.enable", "Runtime.enable"):
            self.send(method)
        self.size()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.socket.close()
        os.killpg(self.process.pid, signal.SIGTERM)  # The command is a wrapper: stop the browser below it too.
        self.process.wait(10)
        self.folder.cleanup()

    def send(self, method, **params):
        self.number += 1
        self.socket.send(json.dumps({"id": self.number, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv(timeout=90))
            if message.get("method") == "Runtime.exceptionThrown":
                self.errors.append(message["params"]["exceptionDetails"].get("exception", {}).get("description", "error")[:500])
            if message.get("id") == self.number:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message["result"]

    def js(self, code):
        result = self.send("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"]["exception"].get("description"))
        return result["result"].get("value")

    def until(self, code, what, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if value := self.js(code):
                    return value
            except RuntimeError:
                pass  # The page is still loading.
            time.sleep(.15)
        self.picture("failure", full=False)
        raise AssertionError(f"Not seen: {what}. See failure.png")

    def size(self, width=1440, height=900, mobile=False):
        self.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=mobile)

    def picture(self, name, full=True):
        time.sleep(.5)
        if full:
            height = self.js("Math.max(900, ...[...document.querySelectorAll('.led-planner')].filter(x => x.getClientRects().length).map(x => x.getBoundingClientRect().bottom + scrollY + 40))")
            self.size(height=min(4000, int(height)))
            time.sleep(.4)
        data = self.send("Page.captureScreenshot", format="png")["data"]
        (self.output / f"{name}.png").write_bytes(base64.b64decode(data))
        if full:
            self.size()
