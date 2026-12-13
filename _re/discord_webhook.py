"""Best-effort, one-way global-chat delivery to a private Discord webhook."""
import json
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


def post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "User-Agent": "PebbleLocal/1.0"},
                                     method="POST")
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=5):
        pass


class DiscordWebhook:
    def __init__(self, url, log):
        self.url = url
        self.log = log
        self.queue = queue.Queue(maxsize=128)
        threading.Thread(target=self._worker, daemon=True).start()

    def submit(self, name, text):
        # Discord's limit is measured in UTF-16 code units; keep the name too.
        prefix = f"**{name}**: "
        limit = 2000 - len(prefix.encode("utf-16-le")) // 2
        encoded = text.encode("utf-16-le", errors="replace")
        if len(encoded) > limit * 2:
            text = encoded[:(limit - 1) * 2].decode("utf-16-le", errors="ignore") + "…"
        payload = {"content": prefix + text, "allowed_mentions": {"parse": []}}
        try:
            self.queue.put_nowait(payload)
        except queue.Full:
            self.log("Discord webhook queue full; message dropped")

    def _worker(self):
        while True:
            payload = self.queue.get()
            try:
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
    log("Discord webhook enabled for explicit global chat")
    return DiscordWebhook(url, log)
