"""Background network session for the minimal GUI client.

TCP/TLS connection, `hello` -> `welcome` handshake, and a worker thread that
pumps JSON frames both ways.  All UI interaction goes through `NetClient` and
a thread-safe `queue.Queue` of `(kind, payload)` events.
"""
from __future__ import annotations

import errno
import json
import os
import queue
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .protocol import (
    BUILD, DEFAULT_SERVER, DEFAULT_WORLD_SIZE, PROTOCOL_VERSION,
    PacketDecoder, ProtocolError, encode_frame, parse_address, realm_home,
)

PING_INTERVAL = 5.0
HANDSHAKE_TIMEOUT = 20.0
READ_TIMEOUT = 0.05
DEFAULT_WEB_URL = "https://pebbleworlds.com"
RECONNECT_TOKEN_RE = re.compile(r"[0-9a-fA-F]{64}")


@dataclass
class ConnectionConfig:
    address: str = DEFAULT_SERVER
    name: str = "qwen"
    token: str = ""
    invite: str = ""
    password: str = ""
    web_url: str = ""
    world_size: int = DEFAULT_WORLD_SIZE
    build: int = BUILD
    auto_join: bool = True
    extra: dict = field(default_factory=dict)


@dataclass
class SessionInfo:
    player_id: str
    player_name: str
    reconnect: str
    home_seed: int
    home_terrain: int
    mirror: bool
    welcome: dict


def find_default_token() -> str:
    """Find a reconnect token from env or ./reconnect_token (never printed)."""
    for env_name in ("PEBBLE_RECONNECT", "PEBBLE_GUI_TOKEN"):
        value = os.environ.get(env_name, "").strip()
        if value:
            return value
    for candidate in (Path.cwd() / "reconnect_token",
                      Path(__file__).resolve().parent.parent / "reconnect_token"):
        try:
            if candidate.is_file():
                value = candidate.read_text(encoding="utf-8").strip()
                if value:
                    return value
        except OSError:
            pass
    return ""


def looks_like_reconnect_token(value: str) -> bool:
    """Official reconnect tokens are 64 hex chars; a password usually isn't."""
    return bool(RECONNECT_TOKEN_RE.fullmatch((value or "").strip()))


def parse_name_credentials(name: str, password: str = ""):
    """Accept `name:password` in the name field as well as a separate password."""
    name = (name or "").strip()
    password = (password or "").strip()
    if ":" in name:
        left, right = name.split(":", 1)
        left, right = left.strip(), right.strip()
        if left and right:
            name = left
            if not password:
                password = right
    return name, password


def _default_install_id() -> str:
    appdata = os.environ.get("APPDATA")
    if appdata:
        try:
            value = (Path(appdata) / "Pebble" / "multiplayer" / "install-id").read_text(
                encoding="utf-8").strip()
            if value:
                return value
        except OSError:
            pass
    return "0" * 32


def website_login(username: str, password: str, web_url: str = "",
                  install: str = "") -> str:
    """Exchange Pebble username/password for a `pb_...` invite ticket."""
    base = (web_url or os.environ.get("PEBBLE_WEB_URL") or DEFAULT_WEB_URL).strip()
    base = base.rstrip("/") or DEFAULT_WEB_URL
    if "://" not in base:
        base = "https://" + base
    payload = json.dumps({
        "username": username,
        "password": password,
        "install": install or _default_install_id(),
    }, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        base + "/api/game-login", data=payload,
        headers={"Content-Type": "application/json",
                 "User-Agent": f"Pebble/{BUILD}"},
        method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8", "replace")
            data = json.loads(body)
    except urllib.error.HTTPError as exc:
        message = None
        try:
            message = json.loads(exc.read().decode("utf-8", "replace")).get("error")
        except Exception:
            pass
        raise ConnectionError(
            f"login failed: {message or f'HTTP {exc.code}'}") from exc
    except (OSError, ValueError) as exc:
        raise ConnectionError(f"could not reach login server: {exc}") from exc
    ticket = data.get("ticket") if isinstance(data, dict) else None
    if not isinstance(ticket, str) or not ticket.startswith("pb_"):
        raise ConnectionError("login failed: server returned no ticket")
    return ticket


def resolve_hello_credentials(name: str, token: str = "", invite: str = "",
                              password: str = "", web_url: str = "",
                              login_func=None):
    """Return `(invite, reconnect)` for `hello`.

    Password login obtains a fresh website ticket; an explicit invite ticket is
    always sent with `reconnect: null` so a stale reconnect token from another
    account/session cannot make the official server reject the hello.
    """
    token = (token or "").strip()
    invite = (invite or "").strip()
    password = (password or "").strip()
    if password:
        ticket = (login_func or website_login)(name, password, web_url)
        return (str(ticket).strip(), None)
    if invite:
        return (invite, None)
    return (None, token or None)


def _is_would_block(exc: BaseException) -> bool:
    """Windows SSL/socket read timeouts can surface as WSAEWOULDBLOCK 10035."""
    if isinstance(exc, (socket.timeout, TimeoutError, ssl.SSLWantReadError,
                        ssl.SSLWantWriteError, BlockingIOError)):
        return True
    return (getattr(exc, "winerror", None) in (10035, 10036, 10037)
            or isinstance(exc, OSError)
            and exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINPROGRESS))


def _describe_error(exc: BaseException) -> str:
    if isinstance(exc, socket.timeout) or _is_would_block(exc):
        return "timed out"
    if isinstance(exc, ssl.SSLError):
        return f"TLS error: {exc}"
    return str(exc) or exc.__class__.__name__


class NetClient:
    """One live connection with a background reader thread."""

    def __init__(self, sock, decoder: PacketDecoder, config: ConnectionConfig,
                 info: SessionInfo, events: queue.Queue):
        self.sock = sock
        self.decoder = decoder
        self.config = config
        self.info = info
        self.events = events
        self.realm = realm_home(info.player_id)
        self.joined = False
        self.current_realm = None
        self._send_lock = threading.Lock()
        self._stop = threading.Event()
        self._closed = False
        self._thread = None
        self._ping_nonce = 0
        self.packets_sent = 0
        self.packets_received = 0

    @classmethod
    def open(cls, config: ConnectionConfig, events: queue.Queue):
        tls, host, port = parse_address(config.address)
        name, password = parse_name_credentials(config.name, config.password)
        if not name:
            raise ValueError("name is required")
        token = (config.token or "").strip()
        invite, reconnect = resolve_hello_credentials(
            name, token=token, invite=config.invite, password=password,
            web_url=config.web_url)
        raw = socket.create_connection((host, port), timeout=HANDSHAKE_TIMEOUT)
        raw.settimeout(HANDSHAKE_TIMEOUT)
        sock = raw
        if tls:
            context = ssl.create_default_context()
            try:
                sock = context.wrap_socket(raw, server_hostname=host)
            except Exception:
                raw.close()
                raise
        decoder = PacketDecoder()
        deadline = time.monotonic() + HANDSHAKE_TIMEOUT
        hello = {
            "type": "hello", "version": PROTOCOL_VERSION, "name": name,
            "invite": invite, "reconnect": reconnect, "build": config.build,
        }
        try:
            sock.sendall(encode_frame(hello))
            welcome = None
            while welcome is None:
                while True:
                    packet = decoder.next_packet()
                    if packet is None:
                        break
                    kind = packet.get("type")
                    if kind == "welcome":
                        welcome = packet
                        break
                    if kind == "error":
                        raise ConnectionError(f"server rejected hello: {packet.get('message', 'error')}")
                    if kind == "update_required":
                        raise ConnectionError(f"server requires another build: {packet}")
                if welcome is not None:
                    break
                if time.monotonic() >= deadline:
                    raise ConnectionError("timed out waiting for welcome")
                try:
                    chunk = sock.recv(65536)
                except OSError as exc:
                    if _is_would_block(exc):
                        continue
                    raise
                if not chunk:
                    raise ConnectionError("server closed the connection during handshake")
                decoder.feed(chunk)
            player = welcome.get("player") or {}
            player_id = player.get("id")
            if not isinstance(player_id, str) or not player_id:
                raise ConnectionError("welcome.player.id missing")
            home_seed = welcome.get("home_seed")
            if not isinstance(home_seed, int):
                home_seed = 0
            info = SessionInfo(
                player_id=player_id,
                player_name=player.get("name") or name,
                reconnect=welcome.get("reconnect") or token,
                home_seed=home_seed,
                home_terrain=int(welcome.get("home_terrain") or 0),
                mirror=bool(welcome.get("mirror", False)),
                welcome=welcome,
            )
            sock.settimeout(READ_TIMEOUT)
            client = cls(sock, decoder, config, info, events)
            # Lobby requests observed from the reference client / captures.
            client.send({"type": "list_realms"}, trace=False)
            client.send({"type": "get_progress"}, trace=False)
            client.send({"type": "get_paintings"}, trace=False)
            client.send({"type": "client_info", "install": "0" * 32,
                         "platform": "windows-x64"}, trace=False)
            if config.auto_join:
                client.join(realm_home(player_id), trace=False)
            client.events.put(("connected", client, info))
            client._thread = threading.Thread(
                target=client._worker, name="pebble-gui-net", daemon=True)
            client._thread.start()
            return client
        except Exception:
            try:
                sock.close()
            except OSError:
                pass
            raise

    def send(self, packet: dict, trace: bool = True) -> bool:
        if self._closed or self._stop.is_set():
            return False
        try:
            data = encode_frame(packet)
        except (ProtocolError, ValueError, TypeError) as exc:
            self.events.put(("error", f"could not encode {packet.get('type', '?')}: {exc}"))
            return False
        deadline = time.monotonic() + 10.0
        try:
            while True:
                try:
                    with self._send_lock:
                        self.sock.sendall(data)
                    break
                except OSError as exc:
                    if _is_would_block(exc) and time.monotonic() < deadline:
                        time.sleep(0.005)
                        continue
                    raise
            self.packets_sent += 1
            if trace:
                self.events.put(("tx", packet))
            return True
        except OSError as exc:
            self.events.put(("error", f"send failed: {_describe_error(exc)}"))
            return False

    def join(self, realm: dict, trace: bool = True) -> bool:
        self.realm = realm
        self.joined = False
        return self.send({"type": "join", "realm": realm}, trace=trace)

    def chat(self, text: str, global_chat: bool = False, friends: bool = False,
             look: int = 0) -> bool:
        packet = {"type": "channel_chat", "text": text, "global": bool(global_chat),
                  "look": int(look) & 0xFFFFFFFF}
        if friends:
            packet["friends"] = True
        return self.send(packet)

    def edit(self, positions_states, realm=None) -> bool:
        """Send one edit_blocks frame with `[(x,y,z,state), ...]`."""
        edits = []
        for item in positions_states:
            x, y, z, state = item
            edits.append({"position": [int(x), int(y), int(z)], "state": int(state)})
        packet = {"type": "edit_blocks", "realm": realm or self.realm, "edits": edits}
        return self.send(packet)

    def pose(self, position, yaw: float, motion: int) -> bool:
        return self.send({
            "type": "pose_motion", "position": [float(v) for v in position],
            "yaw": float(yaw), "motion": int(motion) & 0xFFFFFFFFFFFFFFFF,
        }, trace=False)

    def close(self, graceful: bool = True):
        if self._closed:
            return
        self._stop.set()
        if graceful:
            try:
                self.send({"type": "leaving", "why": "title"}, trace=True)
            except Exception:
                pass
        try:
            with self._send_lock:
                self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            with self._send_lock:
                self.sock.close()
        except OSError:
            pass
        self._closed = True

    def _worker(self):
        last_ping = time.monotonic()
        reason = "connection closed"
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if now - last_ping >= PING_INTERVAL:
                    last_ping = now
                    self._ping_nonce = (self._ping_nonce + 1) & 0xFFFFFFFFFFFFFFFF
                    if not self.send({"type": "ping", "nonce": self._ping_nonce}, trace=False):
                        break
                try:
                    chunk = self.sock.recv(65536)
                except OSError as exc:
                    if _is_would_block(exc):
                        continue
                    reason = _describe_error(exc)
                    break
                if not chunk:
                    reason = "server closed the connection"
                    break
                self.decoder.feed(chunk)
                while True:
                    try:
                        packet = self.decoder.next_packet()
                    except ProtocolError as exc:
                        reason = str(exc)
                        raise ConnectionError(reason) from exc
                    if packet is None:
                        break
                    self.packets_received += 1
                    kind = packet.get("type")
                    if kind == "joined":
                        if isinstance(packet.get("realm"), dict):
                            self.current_realm = packet["realm"]
                        self.joined = True
                        self.events.put(("packet", packet))
                        self.send({"type": "get_block_snapshot",
                                   "realm": self.current_realm or self.realm}, trace=False)
                    elif kind == "update_required":
                        self.events.put(("packet", packet))
                        reason = f"server requires another build: {packet}"
                        raise ConnectionError(reason)
                    else:
                        self.events.put(("packet", packet))
        except ConnectionError as exc:
            reason = str(exc)
        except OSError as exc:
            reason = _describe_error(exc)
        finally:
            was_stopped = self._stop.is_set()
            self._closed = True
            try:
                self.sock.close()
            except OSError:
                pass
            if not was_stopped:
                self.events.put(("disconnected", reason))
