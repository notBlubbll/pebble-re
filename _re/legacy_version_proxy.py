"""Opt-in build-number shim in front of an existing loopback Pebble proxy.

Only a matching first hello is rewritten. All later traffic is relayed as-is.
This is a compatibility experiment, not a protocol translator.
"""
import argparse
import json
import socket
import socketserver
import struct
import threading

MAX_FIRST_FRAME = 1024 * 1024


def rewrite_hello(frame, from_build, to_build):
    try:
        message = json.loads(frame)
    except (ValueError, UnicodeDecodeError):
        return frame
    if (not isinstance(message, dict) or message.get("type") != "hello"
            or type(message.get("build")) is not int or message["build"] != from_build):
        return frame
    message["build"] = to_build
    return json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def receive_exact(sock, length):
    chunks = []
    while length:
        chunk = sock.recv(length)
        if not chunk:
            raise EOFError("incomplete first frame")
        chunks.append(chunk)
        length -= len(chunk)
    return b"".join(chunks)


def relay(src, dst):
    try:
        while True:
            chunk = src.recv(65536)
            if not chunk:
                break
            dst.sendall(chunk)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def serve_connection(client, upstream, from_build, to_build):
    try:
        size = struct.unpack(">I", receive_exact(client, 4))[0]
        if size > MAX_FIRST_FRAME:
            return
        first = receive_exact(client, size)
        first = rewrite_hello(first, from_build, to_build)
        upstream.sendall(struct.pack(">I", len(first)) + first)
        threads = [threading.Thread(target=relay, args=(client, upstream), daemon=True),
                   threading.Thread(target=relay, args=(upstream, client), daemon=True)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    except (OSError, EOFError):
        pass


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            with socket.create_connection(("127.0.0.1", self.server.upstream_port), timeout=10) as upstream:
                upstream.settimeout(None)
                serve_connection(self.request, upstream, self.server.from_build, self.server.to_build)
        except OSError:
            pass


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Never log traffic, account data or tickets.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--upstream-port", type=int, default=28443)
    parser.add_argument("--from-build", type=int, required=True)
    parser.add_argument("--to-build", type=int, required=True)
    args = parser.parse_args()
    if not (1 <= args.port <= 65535 and 1 <= args.upstream_port <= 65535
            and args.port != args.upstream_port and args.from_build > 0 and args.to_build > 0):
        parser.error("choose distinct valid ports and positive build numbers")
    with Server(("127.0.0.1", args.port), Handler) as server:
        server.upstream_port = args.upstream_port
        server.from_build = args.from_build
        server.to_build = args.to_build
        server.serve_forever()


if __name__ == "__main__":
    main()
