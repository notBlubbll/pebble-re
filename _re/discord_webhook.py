"""Best-effort, one-way global-chat and painting delivery to a Discord webhook."""
import json
import os
import queue
import re
import threading
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def valid_url(url):
    if not isinstance(url, str):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc == "discord.com"
                and not parsed.query and not parsed.fragment
                and re.fullmatch(r"/api/webhooks/[0-9]+/[A-Za-z0-9._-]+", parsed.path) is not None)
    except ValueError:
        return False


def post(url, payload, files=None):
    headers = {"User-Agent": "PebbleLocal/1.0"}
    if files:
        boundary = "----PebbleWebhook" + os.urandom(12).hex()
        body = bytearray()
        body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                 f'name="payload_json"\r\nContent-Type: application/json\r\n\r\n').encode("utf-8")
        body += json.dumps(payload).encode("utf-8") + b"\r\n"
        for index, (filename, data, content_type) in enumerate(files):
            safe = re.sub(r'[\r\n"\\]', "_", str(filename))[:120] or "image.png"
            body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="files[{index}]"; filename="{safe}"\r\n'
                     f"Content-Type: {content_type}\r\n\r\n").encode("utf-8")
            body += bytes(data) + b"\r\n"
        body += f"--{boundary}--\r\n".encode("ascii")
        data = bytes(body)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    else:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=5):
        pass


class DiscordWebhook:
    def __init__(self, url, log, *, paintings=True):
        self.url = url
        self.log = log
        self.paintings = bool(paintings)
        self.queue = queue.Queue(maxsize=128)
        threading.Thread(target=self._worker, daemon=True).start()

    @staticmethod
    def _clip(text, limit):
        # Discord's limit is measured in UTF-16 code units.
        encoded = text.encode("utf-16-le", errors="replace")
        if len(encoded) > limit * 2:
            suffix = "\u2026"
            keep = max(0, limit - 1)
            return encoded[:keep * 2].decode("utf-16-le", errors="ignore") + suffix
        return text

    def submit(self, name, text):
        prefix = f"**{name}**: "
        limit = 2000 - len(prefix.encode("utf-16-le")) // 2
        payload = {"content": prefix + self._clip(text, limit),
                   "allowed_mentions": {"parse": []}}
        try:
            self.queue.put_nowait((payload, None))
        except queue.Full:
            self.log("Discord webhook queue full; message dropped")

    def submit_image(self, content, filename, png_bytes):
        if not self.paintings:
            return
        payload = {"content": self._clip(content, 2000),
                   "allowed_mentions": {"parse": []}}
        files = [(filename, bytes(png_bytes), "image/png")]
        try:
            self.queue.put_nowait((payload, files))
        except queue.Full:
            self.log("Discord webhook queue full; image dropped")

    def _worker(self):
        while True:
            payload, files = self.queue.get()
            try:
                if files:
                    post(self.url, payload, files=files)
                else:
                    post(self.url, payload)
            except Exception:
                # Exceptions can contain the secret URL: never log them.
                self.log("Discord webhook delivery failed; message dropped")
            finally:
                self.queue.task_done()


def load(path, log):
    try:
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        log("Discord webhook config unavailable or invalid")
        return None
    if not isinstance(config, dict) or config.get("enabled") is not True:
        return None
    url = config.get("url")
    if not valid_url(url):
        log("Discord webhook config contains an invalid URL")
        return None
    paintings = config.get("paintings", True) is not False
    log("Discord webhook enabled for explicit global chat and paintings")
    return DiscordWebhook(url, log, paintings=paintings)
