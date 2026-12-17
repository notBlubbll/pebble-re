"""Best-effort, one-way global-chat, presence and painting delivery to Discord."""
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
    def __init__(self, url, log, *, paintings=True, chat_url=None, paintings_url=None):
        self.url = url
        self.chat_url = chat_url or url
        self.paintings_url = paintings_url or url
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

    def _enqueue(self, url, payload, files=None, what="message"):
        try:
            self.queue.put_nowait((url, payload, files))
        except queue.Full:
            self.log(f"Discord webhook queue full; {what} dropped")

    def submit(self, name, text):
        prefix = f"**{name}**: "
        limit = 2000 - len(prefix.encode("utf-16-le")) // 2
        payload = {"content": prefix + self._clip(text, limit),
                   "allowed_mentions": {"parse": []}}
        self._enqueue(self.chat_url, payload)

    def submit_notice(self, text):
        payload = {"content": self._clip(text, 2000),
                   "allowed_mentions": {"parse": []}}
        self._enqueue(self.chat_url, payload)

    def submit_image(self, content, filename, png_bytes, thread_name=None):
        if not self.paintings:
            return
        payload = {"content": self._clip(content, 2000),
                   "allowed_mentions": {"parse": []}}
        if thread_name:
            title = re.sub(r"\s+", " ", str(thread_name)).strip() or "Painting"
            payload["thread_name"] = self._clip(title, 100)
        files = [(filename, bytes(png_bytes), "image/png")]
        self._enqueue(self.paintings_url, payload, files, what="image")

    def _worker(self):
        while True:
            url, payload, files = self.queue.get()
            try:
                if files:
                    post(url, payload, files=files)
                else:
                    post(url, payload)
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
    url = config.get("url") or config.get("chat_url") or config.get("paintings_url")
    chat_url = config.get("chat_url", url)
    paintings_url = config.get("paintings_url", url)
    if not (valid_url(url) and valid_url(chat_url) and valid_url(paintings_url)):
        log("Discord webhook config contains an invalid URL")
        return None
    paintings = config.get("paintings", True) is not False
    log("Discord webhook enabled for join/leave, global chat and paintings")
    return DiscordWebhook(url, log, paintings=paintings,
                          chat_url=chat_url, paintings_url=paintings_url)
