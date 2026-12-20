"""Discord bridge tests; all webhook deliveries are intercepted locally."""
import base64
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from _re import discord_webhook
from _re.test_server_protocol import Wire, synthetic_server_environment


URL = "https://discord.com/api/webhooks/123456789/synthetic-token"
ROOT = Path(__file__).resolve().parent


class DiscordWebhookTests(unittest.TestCase):
    def test_https_post_uses_json_and_disables_redirects(self):
        response = MagicMock()
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(discord_webhook.urllib.request, "build_opener", return_value=opener) as build:
            payload = {"content": "synthetic", "allowed_mentions": {"parse": []}}
            discord_webhook.post(URL, payload)
        self.assertIsInstance(build.call_args.args[0], discord_webhook.NoRedirect)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, URL)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), payload)
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 5)

    def test_config_validation_and_secret_safe_errors(self):
        self.assertTrue(discord_webhook.valid_url(URL))
        for url in ("http://discord.com/api/webhooks/1/token", "https://discord.com.evil/api/webhooks/1/token",
                    "https://discord.com@evil/api/webhooks/1/token", URL + "?x=1", URL + "#x", None):
            self.assertFalse(discord_webhook.valid_url(url))
        logs = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "discord-webhook.json"
            self.assertIsNone(discord_webhook.load(path, logs.append))
            path.write_text(json.dumps({"enabled": False, "url": URL}), encoding="utf-8")
            self.assertIsNone(discord_webhook.load(path, logs.append))
            path.write_text(json.dumps({"enabled": True, "url": URL}), encoding="utf-8")
            bridge = discord_webhook.load(path, logs.append)
            with patch.object(discord_webhook, "post", side_effect=RuntimeError(URL)):
                bridge.submit("Test", "hello")
                bridge.queue.join()
            self.assertTrue(any("delivery failed" in line for line in logs))
            self.assertNotIn(URL, " ".join(logs))

    def test_image_post_uses_multipart_attachment(self):
        response = MagicMock()
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 16
        with patch.object(discord_webhook.urllib.request, "build_opener", return_value=opener):
            discord_webhook.post(URL, {"content": "art", "allowed_mentions": {"parse": []}},
                                 files=[("painting-test.png", png, "image/png")])
        request = opener.open.call_args.args[0]
        content_type = request.get_header("Content-type") or request.headers.get("Content-type")
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        body = request.data
        self.assertIn(b'name="payload_json"', body)
        self.assertIn(b'name="files[0]"; filename="painting-test.png"', body)
        self.assertIn(b"Content-Type: image/png", body)
        self.assertIn(png, body)
        self.assertIn(json.dumps({"content": "art", "allowed_mentions": {"parse": []}}).encode(), body)

    def test_submit_image_can_be_disabled(self):
        sent = []
        bridge = discord_webhook.DiscordWebhook(URL, lambda _: None, paintings=False)
        with patch.object(discord_webhook, "post", side_effect=lambda *a, **k: sent.append((a, k))):
            bridge.submit_image("art", "painting.png", b"png")
            bridge.queue.join()
        self.assertEqual(sent, [])

    def test_chat_and_painting_urls_are_routed_separately(self):
        chat = "https://discord.com/api/webhooks/111/chat-token"
        paintings = "https://discord.com/api/webhooks/222/paint-token"
        sent = []
        bridge = discord_webhook.DiscordWebhook(URL, lambda _: None,
                                                chat_url=chat, paintings_url=paintings)
        with patch.object(discord_webhook, "post",
                          side_effect=lambda url, payload, files=None: sent.append((url, payload, files))):
            bridge.submit("Alice", "hello")
            bridge.submit_notice("**Bob** joined the world")
            bridge.submit_image("art", "painting.png", b"png", thread_name="  My   Art  ")
            bridge.queue.join()
        self.assertEqual([entry[0] for entry in sent], [chat, chat, paintings])
        self.assertEqual(sent[1][1]["content"], "**Bob** joined the world")
        self.assertEqual(sent[2][1]["thread_name"], "My Art")
        self.assertEqual(sent[2][2], [("painting.png", b"png", "image/png")])
        logs = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "discord-webhook.json"
            path.write_text(json.dumps({"enabled": True, "url": URL,
                                        "chat_url": chat, "paintings_url": paintings}), encoding="utf-8")
            bridge = discord_webhook.load(path, logs.append)
            self.assertEqual((bridge.chat_url, bridge.paintings_url), (chat, paintings))
            path.write_text(json.dumps({"enabled": True, "url": URL,
                                        "chat_url": "http://discord.com/api/webhooks/1/x"}), encoding="utf-8")
            self.assertIsNone(discord_webhook.load(path, logs.append))

    def test_message_content_mentions_and_length(self):
        sent = []
        bridge = discord_webhook.DiscordWebhook(URL, lambda _: None)
        with patch.object(discord_webhook, "post", side_effect=lambda _, payload: sent.append(payload)):
            bridge.submit("Test", "@everyone " + "😀" * 2000)
            bridge.queue.join()
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["allowed_mentions"], {"parse": []})
        self.assertTrue(sent[0]["content"].startswith("**Test**: @everyone"))
        self.assertLessEqual(len(sent[0]["content"].encode("utf-16-le")) // 2, 2000)
        self.assertTrue(sent[0]["content"].endswith("…"))

    def test_published_painting_is_forwarded_as_png_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "discord-webhook.json").write_text(json.dumps({"enabled": True, "url": URL}), encoding="utf-8")
            sink = root / "sink.jsonl"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=tmp,
                       PEBBLE_CAPTURE_DIR=tmp, PEBBLE_REFERENCE_CAPTURE="", PEBBLE_ACCOUNT_DB="",
                       PEBBLE_UNTAGGED_CHAT="", PEBBLE_ADMIN_API_PORT="",
                       PEBBLE_DISCORD_TEST_SINK=str(sink))
            env.update(synthetic_server_environment(tmp))
            runner = (
                "import base64,json,os,runpy; from _re import discord_webhook as d\n"
                "def capture(url,payload,files=None):\n"
                " rec={'payload':payload}\n"
                " if files:\n"
                "  rec['files']=[{'filename':f[0],'content_type':f[2],'b64':base64.b64encode(f[1]).decode()} for f in files]\n"
                " with open(os.environ['PEBBLE_DISCORD_TEST_SINK'],'a',encoding='utf-8') as f:\n"
                "  f.write(json.dumps(rec)+'\\n')\n"
                "d.post=capture\n"
                "runpy.run_module('_re.server',run_name='__main__')\n"
            )
            proc = subprocess.Popen([sys.executable, "-c", runner], cwd=ROOT.parent, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            wire = None
            try:
                for _ in range(100):
                    try:
                        wire = Wire(port)
                        break
                    except OSError:
                        if proc.poll() is not None:
                            self.fail(proc.stderr.read().decode())
                        time.sleep(.05)
                self.assertIsNotNone(wire)
                wire.send({"type": "hello", "version": 4, "name": "WebhookTest"})
                wire.until("welcome")
                wire.send({"type": "join", "realm": {"kind": "hall"}})
                wire.until("joined")
                draft = {"dimensions": [1, 1], "title": "Webhook Art", "palette": [0] * 256}
                wire.send({"type": "publish_painting", "painting": {"draft": draft}})
                wire.until("painting_shared")
                deadline = time.monotonic() + 4
                records = []
                while time.monotonic() < deadline:
                    if sink.exists():
                        records = [json.loads(line) for line in
                                   sink.read_text(encoding="utf-8").splitlines() if line.strip()]
                        if any(r.get("files") for r in records):
                            break
                    time.sleep(.01)
                records = [r for r in records if r.get("files")]
                self.assertEqual(len(records), 1)
                payload = records[0]["payload"]
                self.assertEqual(payload["allowed_mentions"], {"parse": []})
                self.assertIn('**WebhookTest** published "Webhook Art" (16x16)', payload["content"])
                self.assertEqual(payload["thread_name"], "Webhook Art")
                files = records[0]["files"]
                self.assertEqual(len(files), 1)
                self.assertTrue(files[0]["filename"].startswith("painting-"))
                self.assertTrue(files[0]["filename"].endswith(".png"))
                self.assertEqual(files[0]["content_type"], "image/png")
                png = base64.b64decode(files[0]["b64"])
                self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(Image.open(io.BytesIO(png)).size, (512, 512))
            finally:
                if wire:
                    wire.close()
                proc.terminate()
                proc.wait(timeout=5)
                proc.stderr.close()

    def test_only_explicit_global_chat_crosses_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "discord-webhook.json").write_text(json.dumps({"enabled": True, "url": URL}), encoding="utf-8")
            sink = root / "sink.jsonl"
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=tmp,
                       PEBBLE_CAPTURE_DIR=tmp, PEBBLE_REFERENCE_CAPTURE="", PEBBLE_ACCOUNT_DB="",
                       PEBBLE_UNTAGGED_CHAT="global", PEBBLE_ADMIN_API_PORT="",
                       PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_DISCORD_TEST_SINK=str(sink))
            env.update(synthetic_server_environment(tmp))
            # Replace the delivery function in the subprocess before starting the
            # actual server; no test can reach Discord or the user's webhook.
            runner = (
                "import json,os,runpy; from _re import discord_webhook as d\n"
                "def capture(url,payload):\n"
                " with open(os.environ['PEBBLE_DISCORD_TEST_SINK'],'a',encoding='utf-8') as f:\n"
                "  f.write(json.dumps(payload)+'\\n')\n"
                "d.post=capture\n"
                "runpy.run_module('_re.server',run_name='__main__')\n"
            )
            proc = subprocess.Popen([sys.executable, "-c", runner], cwd=ROOT.parent, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            wire = None
            try:
                for _ in range(100):
                    try:
                        wire = Wire(port)
                        break
                    except OSError:
                        if proc.poll() is not None:
                            self.fail(proc.stderr.read().decode())
                        time.sleep(.05)
                self.assertIsNotNone(wire)
                wire.send({"type": "hello", "version": 4, "name": "WebhookTest"})
                wire.until("welcome")
                # Unjoined players cannot send to the webhook.
                wire.send({"type": "channel_chat", "text": "before join", "global": True})
                wire.until("error")
                wire.send({"type": "join", "realm": {"kind": "hall"}})
                wire.until("joined")
                messages = [
                    {"type": "channel_chat", "text": "tagged public", "global": True},
                    {"type": "channel_chat", "text": "world secret", "global": False},
                    {"type": "channel_chat", "text": "friend secret", "global": True, "friends": True},
                    {"type": "chat", "text": "ambiguous private intent"},
                    {"type": "chat", "text": "/world world command"},
                    {"type": "chat", "text": "/global explicit public"},
                ]
                for msg in messages:
                    wire.send(msg)
                    wire.until("styled_chat")
                deadline = time.monotonic() + 4
                lines = []
                while time.monotonic() < deadline:
                    if sink.exists():
                        lines = sink.read_text(encoding="utf-8").splitlines()
                        if len(lines) >= 3:
                            break
                    time.sleep(.01)
                # This ping ensures all in-game frames have been handled before
                # checking the intercepted output.
                wire.send({"type": "ping", "nonce": 500})
                wire.until("pong")
                wire.close()
                wire = None
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    if sink.exists():
                        lines = sink.read_text(encoding="utf-8").splitlines()
                        if len(lines) >= 4:
                            break
                    time.sleep(.01)
                payloads = [json.loads(line) for line in lines]
                self.assertEqual([p["content"] for p in payloads],
                                 ["**WebhookTest** joined the server",
                                  "**WebhookTest**: tagged public",
                                  "**WebhookTest**: explicit public",
                                  "**WebhookTest** left the server"])
                self.assertTrue(all(p["allowed_mentions"] == {"parse": []} for p in payloads))
            finally:
                if wire:
                    wire.close()
                proc.terminate()
                proc.wait(timeout=5)
                proc.stderr.close()


if __name__ == "__main__":
    unittest.main()
