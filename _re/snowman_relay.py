"""TCP relay that injects the Hall snowman marker into one client's stream.

The shared dev server sends the marker only to the first client that joins the
Hall (``_hallSnowmanActive`` stays set while any client is there), so a test
client joining later never exercises the marker path - the very path that used
to crash relocated clients about a second after the marker.

This relay sits between one throwaway client and the real server:

- every client -> server frame is forwarded unchanged;
- server -> client frames are forwarded, and once the client's Hall ``joined``
  frame has been relayed one extra ``error`` frame carrying the marker is
  injected (exactly what the server would have sent);
- an old-style ``\\u0001\\u0003snowman`` error frame is rewritten to the current
  ``\\u0001\\u0010snowman`` marker instead (length prefix re-encoded).

Frames are 4-byte big-endian length + UTF-8 JSON, the wire format of the game
socket (docs/protocol/PROTOCOL.md).

    python -m _re.snowman_relay --listen 28544 --upstream 127.0.0.1:28444 --log relay.log
    # then point the client at it:
    python -m mods.clientside.src.launcher --launch --local --server 127.0.0.1:28544
"""
import argparse
import codecs
import json
import socket
import struct
import threading
import time

MAX_FRAME = 16 * 1024 * 1024
SNOWMAN_MARKER = "\u0001\u0010snowman"
OLD_SNOWMAN = "\u0001\u0003snowman"


def decode_markers(texts):
    """Command-line marker texts with Python escapes (``\\u0001``) decoded."""
    return tuple(codecs.decode(text, "unicode_escape") for text in texts)


def log_to(path, message):
    line = f"{time.strftime('%H:%M:%S')} {message}"
    print(line, flush=True)
    if path:
        from pathlib import Path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as out:
            out.write(line + "\n")


def send_frame(sock, payload, lock=None):
    data = struct.pack(">I", len(payload)) + payload
    if lock:
        with lock:
            sock.sendall(data)
    else:
        sock.sendall(data)


def pump_frames(source, sink, log_path, state, write_lock, drop=(), inject_marker=True,
                extra_markers=()):
    """Relay server -> client frames, injecting/rewriting the snowman marker and,
    once, every text in ``extra_markers`` (extension markers) after the Hall
    ``joined`` frame."""
    buffer = b""
    while True:
        try:
            chunk = source.recv(65536)
        except OSError:
            return
        if not chunk:
            return
        buffer += chunk
        while len(buffer) >= 4:
            size = struct.unpack(">I", buffer[:4])[0]
            if size > MAX_FRAME:
                return
            if len(buffer) < 4 + size:
                break
            payload = buffer[4:4 + size]
            buffer = buffer[4 + size:]
            injected = None
            try:
                message = json.loads(payload.decode("utf-8"))
            except ValueError:
                message = None
            if isinstance(message, dict):
                kind = message.get("type")
                if kind in drop:
                    log_to(log_path, f"dropped {kind} frame")
                    continue
                if (kind == "error" and isinstance(message.get("message"), str)
                        and message["message"].startswith(OLD_SNOWMAN)):
                    message["message"] = SNOWMAN_MARKER + message["message"][len(OLD_SNOWMAN):]
                    payload = json.dumps(message, separators=(",", ":")).encode("utf-8")
                    log_to(log_path, "rewrote old snowman marker to the current one")
                elif (kind == "joined" and (inject_marker or extra_markers)
                      and (message.get("realm") or {}).get("kind") == "hall"):
                    state["hall_joined"] = True
                    if inject_marker:
                        injected = json.dumps({"type": "error", "message": SNOWMAN_MARKER},
                                              separators=(",", ":")).encode("utf-8")
                if kind == "joined":
                    realm_kind = (message.get("realm") or {}).get("kind", "?")
                    state["joined_count"] = state.get("joined_count", 0) + 1
                    state["joined_kinds"] = state.get("joined_kinds", set())
                    state["joined_kinds"].add(realm_kind)
                    log_to(log_path, f"joined {realm_kind} #{state['joined_count']}")
            send_frame(sink, payload, write_lock)
            if injected is not None and not state.get("injected"):
                state["injected"] = True
                time.sleep(0.2)
                send_frame(sink, injected, write_lock)
                log_to(log_path, "injected snowman marker after joined hall")
            if state.get("hall_joined") and extra_markers and not state.get("extra_sent"):
                state["extra_sent"] = True
                for marker in extra_markers:
                    time.sleep(0.2)
                    send_frame(sink, json.dumps({"type": "error", "message": marker},
                                                separators=(",", ":")).encode("utf-8"),
                               write_lock)
                    log_to(log_path, f"injected extra marker {marker!r} after joined hall")


def handle(client, upstream_addr, log_path, drop=(), inject_marker=True,
           extra_markers=()):
    try:
        upstream = socket.create_connection(upstream_addr, timeout=10)
        upstream.settimeout(None)
    except OSError as exc:
        log_to(log_path, f"upstream connect failed: {exc}")
        client.close()
        return
    state = {"peeks": {}, "chats": []}
    write_lock = threading.Lock()

    def client_to_server():
        buffer = b""
        try:
            while True:
                chunk = client.recv(65536)
                if not chunk:
                    break
                upstream.sendall(chunk)
                # Best-effort evidence: count peek_realm requests and chat lines.
                buffer += chunk
                while len(buffer) >= 4:
                    size = struct.unpack(">I", buffer[:4])[0]
                    if size > MAX_FRAME or len(buffer) < 4 + size:
                        break
                    payload = buffer[4:4 + size]
                    buffer = buffer[4 + size:]
                    try:
                        message = json.loads(payload.decode("utf-8"))
                    except ValueError:
                        continue
                    if not isinstance(message, dict):
                        continue
                    if message.get("type") == "peek_realm":
                        kind = (message.get("realm") or {}).get("kind", "?")
                        count = state["peeks"].get(kind, 0) + 1
                        state["peeks"][kind] = count
                        if count == 1:
                            log_to(log_path, f"peek_realm {kind} (first)")
                    elif message.get("type") in ("chat", "channel_chat"):
                        text = str(message.get("text"))[:80]
                        state["chats"].append(text)
                        log_to(log_path, f"chat: {text}")
                    elif message.get("type") == "pose_motion":
                        # A sparse time series of the client's own pose: enough
                        # to see camera turns and movement without flooding.
                        state["pose_count"] = state.get("pose_count", 0) + 1
                        if state["pose_count"] % 30 == 0:
                            position = message.get("position") or [0, 0, 0]
                            log_to(log_path, "pose [%.3f,%.3f,%.3f] yaw %.4f" % (
                                position[0], position[1], position[2],
                                message.get("yaw") or 0.0))
        except OSError:
            pass
        finally:
            try:
                upstream.shutdown(socket.SHUT_WR)
            except OSError:
                pass

    threading.Thread(target=client_to_server, daemon=True).start()
    pump_frames(upstream, client, log_path, state, write_lock, drop, inject_marker,
                extra_markers)
    log_to(log_path, f"connection ended; peeks: {state['peeks']}; "
                     f"chats: {state['chats']}")
    for sock in (client, upstream):
        try:
            sock.close()
        except OSError:
            pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--listen", default="127.0.0.1:28544", help="relay address")
    parser.add_argument("--upstream", default="127.0.0.1:28444", help="real server address")
    parser.add_argument("--log", default=None, help="append relay evidence here")
    parser.add_argument("--once", action="store_true", help="serve a single connection and exit")
    parser.add_argument("--drop", default="", metavar="TYPES",
                        help="comma list of server frame types to suppress (e.g. homes)")
    parser.add_argument("--no-marker", action="store_true",
                        help="do not inject the Hall snowman marker")
    parser.add_argument("--extra-marker", action="append", default=[], metavar="TEXT",
                        help="another error-frame marker to inject once after the Hall "
                             "join (repeatable); Python escapes such as \\u0001 are "
                             "decoded, e.g. --extra-marker '\\u0001\\u0011CA#00000000' "
                             "(the Hub potling cycle)")
    args = parser.parse_args(argv)
    drop = tuple(part for part in args.drop.split(",") if part)
    inject_marker = not args.no_marker
    extra_markers = decode_markers(args.extra_marker)

    host, _, port = args.listen.rpartition(":")
    upstream_host, _, upstream_port = args.upstream.rpartition(":")
    up_addr = (upstream_host.strip("[]"), int(upstream_port))
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host or "127.0.0.1", int(port)))
    server.listen(8)
    log_to(args.log, f"relay listening on {args.listen} -> {args.upstream}")
    while True:
        client, address = server.accept()
        log_to(args.log, f"relay accept {address[0]}:{address[1]}")
        thread = threading.Thread(target=handle, args=(client, up_addr, args.log, drop,
                                                       inject_marker, extra_markers),
                                  daemon=True)
        thread.start()
        if args.once:
            thread.join()
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
