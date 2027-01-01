"""Per-connection, opt-in requests for split local/server game modes.

This tracks requests, not invisibility: the server may reject them, and a
matching game_mode reply does not establish what another player can see.
"""
import ipaddress
import threading

# A reserved ping nonce is a distinct trigger, not an ordinary /gamemode 2.
# If the proxy is bypassed, this should at most be an ordinary ping; mapping
# of this client event to JSON still needs real-client verification.
TRIGGER_NONCE = 0x504256414E495348


def private_endpoint(value):
    """Accept only the emulator's explicit IPv4 loopback TCP endpoint."""
    try:
        host, port_text = value.rsplit(":", 1)
        address = ipaddress.IPv4Address(host)
        if not port_text.isascii() or not port_text.isdecimal():
            raise ValueError
        port = int(port_text)
        if not address.is_loopback or not 1 <= port <= 65535:
            raise ValueError
        return str(address), port
    except (AttributeError, ValueError):
        raise ValueError("private server must be an explicit IPv4 loopback address and port") from None


class SpectatorToggle:
    def __init__(self, return_mode=None):
        if return_mode not in (None, "survival", "creative"):
            raise ValueError("return mode must be survival or creative, if supplied")
        self.return_mode = return_mode
        self.requested = False
        # A fresh session starts in survival (the client default). `toggle()`
        # still resets `local_mode` to "creative" while requesting server
        # spectator (the split-vanish design: the client stays in creative).
        self.local_mode = "survival"
        self.last_server_mode = None
        self.restore_mode = None
        self._state_lock = threading.Lock()
        self._client_write_lock = threading.Lock()

    def toggle(self):
        with self._state_lock:
            if not self.requested:
                self.restore_mode = (self.last_server_mode if self.last_server_mode in
                                     ("survival", "creative") else self.return_mode)
                if self.restore_mode is None:
                    return None
                self.requested = True
                requested = "spectator"
            else:
                self.requested = False
                requested = self.restore_mode
            self.local_mode = "creative"
            return requested

    def set_local_mode(self, mode):
        with self._state_lock:
            self.local_mode = mode

    def get_local_mode(self):
        with self._state_lock:
            return self.local_mode

    def observe(self, mode):
        if mode in ("survival", "creative", "spectator"):
            with self._state_lock:
                self.last_server_mode = mode

    def send_client(self, sock, data):
        with self._client_write_lock:
            sock.sendall(data)
