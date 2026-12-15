"""Tkinter GUI: console on the left, in-game voxel window on the right.

The client is intentionally minimal and dependency-free (stdlib + Tk).  It
implements the observed Pebble 2026121207 wire session: login, realm joins,
block snapshot/edit overlay, chat, progress pages, outfits, roster/presence,
poses and local movement/action emulation (walk, sprint, sit, swim, sneak,
fly, crawl, climb, glide, ride, block, swing, use).
"""
from __future__ import annotations

import base64
import collections
import json
import math
import os
import queue
import random
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from .net import (
    ConnectionConfig, NetClient, SessionInfo, find_default_token,
    looks_like_reconnect_token, parse_name_credentials,
)
from .protocol import (
    DEFAULT_LOOK, DEFAULT_SERVER, DEFAULT_WORLD_SIZE, BUILD,
    CellsError, RealmBounds, decode_cells_base64, decode_progress_pages,
    encode_progress_pages, pack_look, pack_motion, realm_dimension,
    realm_hall, realm_home, realm_label, unpack_look, unpack_motion,
)
from .terrain import (
    AIR, BLOCKS, HALL_BASE_Y, HALL_REGION, HALL_SPAWN, HOTBAR, MAX_HEIGHT,
    PALETTE_STATES, SEA_LEVEL, Terrain, block_colors, block_name, fold_seed,
    from_pebble_state, hall_column, wire_state_name,
)

# Keep imports tidy: `fold_seed` lives in terrain, not protocol.
try:
    from _re.item_names import NAMES as ITEM_NAMES, LOW_IDS as LOW_ITEM_NAMES
except Exception:  # optional repository helper; the client still runs alone
    ITEM_NAMES, LOW_ITEM_NAMES = {}, {}


SERVER_PRESETS = (
    ("Pebble Official Profile", "tls://pebbleworlds.com:28443"),
    ("Pebble Proxy", "127.0.0.1:28443"),
    ("Pebble Custom", "127.0.0.1:28444"),
    ("Custom Address", None),
)
CUSTOM_PRESET_LABEL = "Custom Address"

PANEL_BG = "#151a21"
LOG_BG = "#0d1117"
FG = "#d7e0ea"
DIM = "#7d8a99"
ACCENT = "#5ab0ff"
ACTIVE_BG = "#2f7fb5"
CHAT_COLOR = "#f1d58b"
OK_COLOR = "#7fd18a"
# Sampled from the official client's `§a` chat (the "Speed set." notice):
# foreground fill rgb(150,220,120) with a dark-green rgb(37,55,30) drop shadow.
JOIN_LEAVE_COLOR = "#96dc78"
JOIN_LEAVE_SHADOW = "#25371e"
ERR_COLOR = "#ff7b72"
WARN_COLOR = "#ffb86c"


def item_label(item_id) -> str:
    try:
        i = int(item_id)
    except (TypeError, ValueError):
        return str(item_id)
    if i in LOW_ITEM_NAMES:
        return LOW_ITEM_NAMES[i]
    if i in ITEM_NAMES:
        return ITEM_NAMES[i]
    return f"item {i}"


def load_local_look() -> int:
    appdata = os.environ.get("APPDATA")
    if appdata:
        path = Path(appdata) / "Pebble" / "settings.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            character = data.get("character")
            if isinstance(character, dict):
                return pack_look(character)
        except (OSError, ValueError, TypeError):
            pass
    return DEFAULT_LOOK


def _color_hex(rgb):
    return "#%02x%02x%02x" % (max(0, min(255, int(rgb[0]))),
                              max(0, min(255, int(rgb[1]))),
                              max(0, min(255, int(rgb[2]))))


def _shade(rgb, factor):
    return _color_hex((rgb[0] * factor, rgb[1] * factor, rgb[2] * factor))


PANEL_BG = "#151a21"
class PebbleGuiApp:
    def __init__(self, root: tk.Tk, args):
        self.root = root
        self.root.title("Pebble Minimal GUI Client")
        self.root.geometry("1440x860")
        self.root.minsize(1080, 680)
        self.root.configure(bg=PANEL_BG)

        self.events: queue.Queue = queue.Queue()
        self.events = self.events
        self.net: NetClient | None = None
        self.connected = False
        self.connecting = False
        self.token_owner = None
        self.web_url = getattr(args, "web_url", None) or os.environ.get("PEBBLE_WEB_URL", "")
        self.session: SessionInfo | None = None
        self.joined = False
        self.realm = None
        self.joined_info = {}
        self.revision = 0
        self.editable = False

        self.bounds = RealmBounds.square(int(args.world_size)
                                         if getattr(args, "world_size", 0) else DEFAULT_WORLD_SIZE)
        self.terrain = Terrain(fold_seed(42), 8)
        self.loaded_seed = 42
        self.loaded_terrain = 8
        self.hall_mode = False
        self.spawn = self.terrain.spawn_position(self.bounds)
        self.pos = list(self.spawn)
        self.vel = [0.0, 0.0, 0.0]
        self.yaw = 0.0
        self.pitch = 0.0
        self.on_ground = False
        self.in_water = False
        self.anim_tick = 0
        self.world_time = 0.0
        self.swing_timer = 0.0
        self.flags = {
            "sit": False, "swim": False, "sneak": False, "fly": False,
            "sprint": False, "crawl": False, "climb": False, "glide": False,
            "ride": False, "block": False, "use": False,
        }
        self.speed_mult = 1.0
        self.motion_override = None
        self.action = "idle"
        self.swing_progress = 0
        self.swing_counter = 0
        self.hurt_counter = 0
        self.moving = False
        self.dead = False
        self.riding_vehicle = None
        self.keys_down = set()
        self.jump_requested = False
        self.drag_last = None
        self.last_command_history = []
        self.history_index = 0

        self.overlay = {}
        self.column_edits = {}
        self._col_cache = {}

        self.players = {}
        self.vehicles = {}
        self.roster = []
        self.friends = []
        self.name_styles = {}
        self.wearing = {}
        self.dimensions = []
        self.dimension_directory = []
        self.dimension_entries = []
        self.server_realms = []
        self.clock = {}
        self.vitals = {}
        self.operator = False
        self.game_mode = "creative"
        self.progress_pages = {}
        self.progress_total = None
        self.profile = None
        self.held_item = 1
        self.selected_block_state = PALETTE_STATES["stone"]

        self.look = load_local_look()
        self.outfit = {"look": self.look, "held": {"id": 1}}
        self.cape = "none"
        self.packet_trace = False
        self.last_packets = collections.deque(maxlen=120)
        self.viewport_chat = collections.deque(maxlen=8)

        self.view_dirty = True
        self.last_tick = time.monotonic()
        self.last_render = 0.0
        self.last_pose = 0.0

        self._build_ui(args)
        self._bind_keys()
        self._log("Pebble Minimal GUI Client — based on hayattgd/pebble_client protocol/terrain.", "sys")
        self._log("Type .help in the console for client commands; plain text sends world chat.", "info")
        self._log("Left: console. Right: in-game window. Drag in the window to look; WASD to move.", "info")
        self.root.after(50, self._tick)

    # ------------------------------------------------------------------ UI
    def _build_ui(self, args):
        root = self.root
        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(0, weight=0, minsize=430)
        root.grid_columnconfigure(1, weight=1)

        left = tk.Frame(root, bg=PANEL_BG, width=430)
        left.grid(row=0, column=0, sticky="nsew")
        left.grid_propagate(False)
        left.grid_rowconfigure(7, weight=1)
        left.grid_columnconfigure(0, weight=1)

        header = tk.Frame(left, bg=PANEL_BG)
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        tk.Label(header, text="PEBBLE // CONSOLE", bg=PANEL_BG, fg=ACCENT,
                 font=("Consolas", 14, "bold")).pack(anchor="w")
        tk.Label(header, text="minimal GUI client · 2026121207 wire protocol",
                 bg=PANEL_BG, fg=DIM, font=("Segoe UI", 8)).pack(anchor="w")

        conn = tk.Frame(left, bg=PANEL_BG)
        conn.grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 4))
        conn.grid_columnconfigure(0, weight=0)
        conn.grid_columnconfigure(1, weight=1)
        conn.grid_columnconfigure(2, weight=0)
        conn.grid_columnconfigure(3, weight=1)

        def label(r, c, text):
            tk.Label(conn, text=text, bg=PANEL_BG, fg=DIM,
                     font=("Segoe UI", 8)).grid(row=r, column=c, sticky="w", padx=(0, 4), pady=1)

        self.server_var = tk.StringVar(value=getattr(args, "server", None)
                                      or os.environ.get("PEBBLE_GUI_SERVER", DEFAULT_SERVER))
        self.name_var = tk.StringVar(value=getattr(args, "name", None)
                                     or os.environ.get("PEBBLE_GUI_NAME", "qwen"))
        self.token_var = tk.StringVar(value=getattr(args, "token", None) or find_default_token())
        self.password_var = tk.StringVar(
            value=getattr(args, "password", None) or os.environ.get("PEBBLE_GUI_PASSWORD", ""))
        self.invite_var = tk.StringVar(value="")
        self.world_var = tk.StringVar(value=str(getattr(args, "world_size", None)
                                                or os.environ.get("PEBBLE_GUI_WORLD_SIZE",
                                                                  DEFAULT_WORLD_SIZE)))

        # Server mode selector: Pebble Official Profile / Pebble Proxy / Pebble Custom / manual.
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Server.TCombobox", fieldbackground=LOG_BG, background=PANEL_BG,
                        foreground=FG, arrowcolor=ACCENT, bordercolor="#2b333e",
                        lightcolor="#2b333e", darkcolor="#2b333e")
        style.map("Server.TCombobox", fieldbackground=[("readonly", LOG_BG)],
                  foreground=[("readonly", FG)], selectbackground=[("readonly", LOG_BG)],
                  selectforeground=[("readonly", FG)])
        self.preset_addresses = {label: address for label, address in SERVER_PRESETS}
        current_address = self.server_var.get().strip() or DEFAULT_SERVER
        current_label = next((label_text for label_text, address in SERVER_PRESETS
                              if address == current_address), CUSTOM_PRESET_LABEL)
        self.preset_var = tk.StringVar(value=current_label)
        label(0, 0, "mode")
        self.preset_box = ttk.Combobox(
            conn, textvariable=self.preset_var, state="readonly",
            values=[label_text for label_text, _ in SERVER_PRESETS],
            style="Server.TCombobox", font=("Consolas", 8))
        self.preset_box.grid(row=0, column=1, columnspan=3, sticky="ew", pady=2, ipady=1)
        self.preset_box.bind("<<ComboboxSelected>>", self._on_preset_selected)
        label(1, 0, "server")
        self.server_entry = tk.Entry(conn, textvariable=self.server_var, bg=LOG_BG, fg=FG,
                                     insertbackground=FG, relief="flat", font=("Consolas", 9))
        self.server_entry.grid(row=1, column=1, columnspan=3, sticky="ew", pady=2, ipady=3)
        self.server_entry.bind("<KeyRelease>", self._on_server_typed)
        label(2, 0, "name")
        self.name_entry = tk.Entry(conn, textvariable=self.name_var, bg=LOG_BG, fg=FG,
                                   insertbackground=FG, relief="flat", font=("Consolas", 9), width=12)
        self.name_entry.grid(row=2, column=1, sticky="ew", pady=2, ipady=3)
        self.name_entry.bind("<KeyRelease>", self._on_name_typed)
        label(2, 2, "world")
        self.world_entry = tk.Entry(conn, textvariable=self.world_var, bg=LOG_BG, fg=FG,
                                    insertbackground=FG, relief="flat", font=("Consolas", 9), width=6)
        self.world_entry.grid(row=2, column=3, sticky="ew", pady=2, ipady=3)
        label(3, 0, "reconnect")
        self.token_entry = tk.Entry(conn, textvariable=self.token_var, bg=LOG_BG, fg=FG,
                                    insertbackground=FG, relief="flat", font=("Consolas", 8), show="*")
        self.token_entry.grid(row=3, column=1, sticky="ew", pady=2, ipady=3)
        label(3, 2, "invite")
        self.invite_entry = tk.Entry(conn, textvariable=self.invite_var, bg=LOG_BG, fg=FG,
                                     insertbackground=FG, relief="flat", font=("Consolas", 8))
        self.invite_entry.grid(row=3, column=3, sticky="ew", pady=2, ipady=3)
        label(4, 0, "password")
        self.password_entry = tk.Entry(conn, textvariable=self.password_var, bg=LOG_BG, fg=FG,
                                       insertbackground=FG, relief="flat", font=("Consolas", 8),
                                       show="*")
        self.password_entry.grid(row=4, column=1, columnspan=3, sticky="ew", pady=2, ipady=3)

        btns = tk.Frame(left, bg=PANEL_BG)
        btns.grid(row=2, column=0, sticky="ew", padx=10, pady=(2, 2))
        self.connect_btn = tk.Button(btns, text="Connect", command=self._connect_clicked,
                                     bg=ACTIVE_BG, fg="white", relief="flat",
                                     font=("Segoe UI", 8, "bold"), width=8, padx=2)
        self.connect_btn.pack(side="left")
        tk.Button(btns, text="Disconnect", command=self._disconnect_clicked,
                  bg="#2b333e", fg=FG, relief="flat", font=("Segoe UI", 8),
                  width=9, padx=2).pack(side="left", padx=2)
        for text, realm in (("Home", "home"), ("Hall", "hall")):
            tk.Button(btns, text=text, command=lambda r=realm: self._run_dot_command(f"join {r}"),
                      bg="#2b333e", fg=FG, relief="flat", font=("Segoe UI", 8),
                      width=4, padx=2).pack(side="left", padx=1)
        tk.Button(btns, text="Realms", command=lambda: self._run_dot_command("realms"),
                  bg="#2b333e", fg=FG, relief="flat", font=("Segoe UI", 8),
                  width=6, padx=2).pack(side="left", padx=1)
        tk.Button(btns, text="Progress", command=lambda: self._run_dot_command("progress"),
                  bg="#2b333e", fg=FG, relief="flat", font=("Segoe UI", 8),
                  width=8, padx=2).pack(side="left", padx=1)

        self.status_var = tk.StringVar(value="Offline")
        self.status_label = tk.Label(left, textvariable=self.status_var, bg="#10351f", fg=OK_COLOR,
                                     font=("Consolas", 8), anchor="w", padx=8, pady=2)
        self.status_label.grid(row=3, column=0, sticky="ew", padx=10, pady=(2, 4))

        toggles = tk.Frame(left, bg=PANEL_BG)
        toggles.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 4))
        self.toggle_buttons = {}
        toggle_names = [
            ("Sit", "sit"), ("Swim", "swim"), ("Sneak", "sneak"), ("Fly", "fly"),
            ("Sprint", "sprint"), ("Crawl", "crawl"), ("Climb", "climb"),
            ("Glide", "glide"), ("Ride", "ride"), ("Block", "block"),
            ("Use", "use"), ("Wave", "wave"),
        ]
        for i, (label_text, name) in enumerate(toggle_names):
            b = tk.Button(toggles, text=label_text, command=lambda n=name: self._toggle_action(n),
                          bg="#232a34", fg=FG, relief="groove", font=("Segoe UI", 8),
                          width=6, pady=2)
            b.grid(row=i // 6, column=i % 6, sticky="ew", padx=1, pady=1)
            toggles.grid_columnconfigure(i % 6, weight=1)
            self.toggle_buttons[name] = b

        extra = tk.Frame(left, bg=PANEL_BG)
        extra.grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 4))
        for text, cmd in (("Outfit", "outfit"), ("Inv", "inv"), ("Save", "save"),
                          ("Packets", "packets on"), ("Clear", "clear")):
            tk.Button(extra, text=text, command=lambda c=cmd: self._run_dot_command(c),
                      bg="#232a34", fg=DIM, relief="flat", font=("Segoe UI", 8),
                      padx=5, pady=1).pack(side="left", padx=1)

        tk.Label(left, text="CONSOLE LOG", bg=PANEL_BG, fg=DIM,
                 font=("Segoe UI", 7, "bold")).grid(row=6, column=0, sticky="w", padx=10)
        log_frame = tk.Frame(left, bg=LOG_BG)
        log_frame.grid(row=7, column=0, sticky="nsew", padx=10, pady=(1, 4))
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)
        self.log = tk.Text(log_frame, bg=LOG_BG, fg=FG, insertbackground=FG, wrap="word",
                           state="disabled", relief="flat", font=("Consolas", 9),
                           padx=6, pady=4, height=10)
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll = tk.Scrollbar(log_frame, command=self.log.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scroll.set)
        for tag, color in (("sys", ACCENT), ("info", FG), ("dim", DIM),
                           ("chat", CHAT_COLOR), ("chat_self", OK_COLOR),
                           ("ok", OK_COLOR), ("error", ERR_COLOR),
                           ("warn", WARN_COLOR), ("cmd", "#c9a7ff"),
                           ("tx", "#65788d"), ("rx", "#65788d"),
                           ("chat_local", JOIN_LEAVE_COLOR)):
            self.log.tag_configure(tag, foreground=color)

        cmd_frame = tk.Frame(left, bg=PANEL_BG)
        cmd_frame.grid(row=8, column=0, sticky="ew", padx=10, pady=(0, 10))
        cmd_frame.grid_columnconfigure(1, weight=1)
        tk.Label(cmd_frame, text=">", bg=PANEL_BG, fg=ACCENT,
                 font=("Consolas", 11, "bold")).grid(row=0, column=0, padx=(0, 4))
        self.cmd_var = tk.StringVar()
        self.cmd_entry = tk.Entry(cmd_frame, textvariable=self.cmd_var, bg=LOG_BG, fg=FG,
                                  insertbackground=FG, relief="flat", font=("Consolas", 10))
        self.cmd_entry.grid(row=0, column=1, sticky="ew", ipady=4)
        self.cmd_entry.bind("<Return>", self._send_command)
        self.cmd_entry.bind("<Up>", self._history_up)
        self.cmd_entry.bind("<Down>", self._history_down)
        tk.Button(cmd_frame, text="Send", command=self._send_command, bg=ACTIVE_BG, fg="white",
                  relief="flat", font=("Segoe UI", 9, "bold"), padx=8).grid(row=0, column=2, padx=(4, 0))

        self.canvas = tk.Canvas(root, bg="#6f9fd8", highlightthickness=0)
        self.canvas.grid(row=0, column=1, sticky="nsew")
        self.canvas.bind("<Configure>", lambda _e: self._mark_dirty())
        self.canvas.bind("<ButtonPress-1>", self._mouse_down)
        self.canvas.bind("<B1-Motion>", self._mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._mouse_up)

    def _bind_keys(self):
        self.root.bind_all("<KeyPress>", self._on_key_press, add="+")
        self.root.bind_all("<KeyRelease>", self._on_key_release, add="+")

    def _typing_focus(self):
        widget = self.root.focus_get()
        return isinstance(widget, (tk.Entry, ttk.Entry, tk.Text, ttk.Spinbox, ttk.Combobox))

    def _on_key_press(self, event):
        if self._typing_focus():
            return
        key = event.keysym.lower()
        if key in ("w", "a", "s", "d", "space", "control_l", "control_r",
                   "shift_l", "shift_r"):
            self.keys_down.add(key)
            if key == "space":
                self.jump_requested = True
            self._mark_dirty()
            return
        if event.state & 0x4:  # Ctrl modifier: don't hotkey
            return
        if key == "f":
            self._toggle_action("fly")
        elif key == "c":
            self._toggle_action("sneak")
        elif key == "z":
            self._toggle_action("sit")
        elif key == "x":
            self._toggle_action("swim")
        elif key == "g":
            self._toggle_action("crawl")
        elif key == "h":
            self._toggle_action("climb")
        elif key == "j":
            self._toggle_action("glide")
        elif key == "k":
            self._toggle_action("ride")
        elif key == "v":
            self._toggle_action("wave")
        elif key == "q":
            self._toggle_action("block")
        elif key == "e":
            self._toggle_action("use")
        elif key == "r":
            self._run_dot_command("spawn")
        elif key == "escape":
            self.cmd_entry.focus_set()

    def _on_key_release(self, event):
        key = event.keysym.lower()
        self.keys_down.discard(key)

    def _mouse_down(self, event):
        self.canvas.focus_set()
        self.drag_last = (event.x, event.y)

    def _mouse_drag(self, event):
        if self.drag_last is None:
            return
        dx = event.x - self.drag_last[0]
        dy = event.y - self.drag_last[1]
        self.drag_last = (event.x, event.y)
        self.yaw = (self.yaw - dx * 0.006) % (2 * math.pi)
        self.pitch = max(-1.45, min(1.45, self.pitch - dy * 0.006))
        self._mark_dirty()

    def _mouse_up(self, _event):
        self.drag_last = None

    def _on_preset_selected(self, _event=None):
        label_text = self.preset_var.get()
        address = self.preset_addresses.get(label_text)
        if address:
            self.server_var.set(address)
            self._log(f"Server mode: {label_text} -> {address}", "dim")
        else:
            self._log("Server mode: Custom Address (edit the server field below).", "dim")

    def _on_server_typed(self, _event=None):
        typed = self.server_var.get().strip()
        fixed = {address for label_text, address in SERVER_PRESETS if address}
        if typed not in fixed and self.preset_var.get() != CUSTOM_PRESET_LABEL:
            self.preset_var.set(CUSTOM_PRESET_LABEL)

    def _on_name_typed(self, _event=None):
        typed, _password = parse_name_credentials(self.name_var.get())
        if (self.token_owner and typed
                and typed.casefold() != self.token_owner.casefold()):
            self.token_var.set("")
            self.token_owner = None
            self._log("Cleared reconnect token for the new account name.", "dim")

    # ------------------------------------------------------------- logging
    def _log(self, text, tag="info"):
        widget = self.log
        widget.configure(state="normal")
        widget.insert("end", text.rstrip("\n") + "\n", tag)
        # keep the widget bounded
        try:
            line_count = int(widget.index("end-1c").split(".")[0])
            if line_count > 900:
                widget.delete("1.0", "151.0")
        except tk.TclError:
            pass
        widget.see("end")
        widget.configure(state="disabled")

    def _mark_dirty(self):
        self.view_dirty = True

    # --------------------------------------------------------- connection
    def _connect_clicked(self):
        self._connect()

    def _disconnect_clicked(self):
        self._disconnect()

    def _set_connecting(self, value):
        self.connecting = value
        self.connect_btn.configure(state="disabled" if value else "normal",
                                   text="Connecting..." if value else "Connect")
        self._update_status()

    def _connect(self):
        if self.connecting:
            return
        if self.connected:
            self._disconnect()
            time.sleep(0.05)
        address = self.server_var.get().strip() or DEFAULT_SERVER
        raw_name = self.name_var.get().strip() or "qwen"
        password = self.password_var.get().strip()
        name, password = parse_name_credentials(raw_name, password)
        if name != raw_name:
            self.name_var.set(name)
        token = self.token_var.get().strip()
        invite = self.invite_var.get().strip()
        # The reconnect field historically also held the password for a fresh
        # login (`femboi` + `*1234567890*`).  Treat any non-64-hex value there
        # as a password when no explicit password/invite was supplied.
        if token and not invite and not password and not looks_like_reconnect_token(token):
            password = token
            token = ""
            self._log("Using password from reconnect field.", "dim")
            self.token_var.set("")
        # A fresh password/invite login must never also send a stale reconnect
        # token: the official server prioritizes `reconnect` and rejects it.
        if password or invite:
            if token:
                self._log("Cleared stale reconnect token for fresh login.", "dim")
            token = ""
            self.token_var.set("")
        elif token and self.token_owner and self.token_owner.casefold() != name.casefold():
            self._log(f"Cleared reconnect token from previous account {self.token_owner}.", "dim")
            token = ""
            self.token_var.set("")
        try:
            world_size = max(2, int(self.world_var.get().strip() or DEFAULT_WORLD_SIZE))
        except ValueError:
            world_size = DEFAULT_WORLD_SIZE
            self.world_var.set(str(world_size))
        if not token and not invite and not password:
            self._log("No reconnect token, password, or invite set. Enter a password, "
                      "a reconnect token, or an invite.", "error")
            return
        self.bounds = RealmBounds.square(world_size)
        cfg = ConnectionConfig(address=address, name=name, token=token,
                               invite=invite, password=password,
                               web_url=self.web_url, world_size=world_size, build=BUILD,
                               auto_join=True)
        self._set_connecting(True)
        self._log(f"Connecting to {address} as {name}...", "info")
        threading.Thread(target=self._connect_worker, args=(cfg,),
                         name="pebble-gui-connect", daemon=True).start()

    def _connect_worker(self, cfg):
        try:
            NetClient.open(cfg, self.events)
        except Exception as exc:
            self.events.put(("connect_failed", str(exc)))

    def _clear_players(self):
        self.players.clear()
        self.vehicles.clear()
        self.riding_vehicle = None

    def _disconnect(self):
        net = self.net
        self.net = None
        self.connected = False
        self.joined = False
        self.connecting = False
        self._clear_players()
        self._set_connecting(False)
        if net is not None:
            try:
                net.close(graceful=True)
            except Exception:
                pass
        self._log("Disconnected.", "warn")
        self._update_status()
        self._mark_dirty()

    # ------------------------------------------------------------- events
    def _tick(self):
        # Schedule the next tick first and never let one bad packet or render
        # edge case kill the Tk event loop (which would freeze the viewport).
        self.root.after(50, self._tick)
        try:
            now = time.monotonic()
            dt = min(0.12, now - self.last_tick)
            self.last_tick = now
            self._drain_events()
            self._update_player(dt)
            if self.connected and self.joined and now - self.last_pose >= 0.1:
                self.last_pose = now
                self._send_pose()
            self._update_toggle_buttons()
            self._update_status(now)
            if self.view_dirty and now - self.last_render >= 0.08:
                self._redraw_viewport()
                self.last_render = now
            elif now - self.last_render >= 0.45:
                self._redraw_viewport()
                self.last_render = now
        except Exception as exc:
            now = time.monotonic()
            if now - getattr(self, "_last_tick_error", 0.0) > 1.0:
                self._last_tick_error = now
                try:
                    self._log(f"Client tick error: {type(exc).__name__}: {exc}", "error")
                except Exception:
                    pass

    def _drain_events(self):
        while True:
            try:
                kind, *payload = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "connected":
                client, info = payload
                self.net = client
                self.session = info
                self.connected = True
                self.joined = False
                self.roster = []
                self._clear_players()
                self._set_connecting(False)
                self._set_terrain(info.home_seed, info.home_terrain)
                self._log(f"Connected as {info.player_name} ({info.player_id}) — "
                          f"home seed {info.home_seed} terrain {info.home_terrain}", "ok")
                self.token_owner = info.player_name
                if info.reconnect and self.token_var.get().strip() != info.reconnect:
                    self.token_var.set(info.reconnect)
                    self._log("Reconnect token updated from welcome.", "dim")
                self.send_outfit()
                self._mark_dirty()
            elif kind == "connect_failed":
                self._set_connecting(False)
                self.connected = False
                self.net = None
                message = str(payload[0])
                if "reconnect credentials were not accepted" in message.lower():
                    self.token_var.set("")
                    self.token_owner = None
                    self._log("Cleared rejected reconnect token; enter the password to sign in fresh.",
                              "dim")
                self._log(f"Connect failed: {message}", "error")
            elif kind == "packet":
                self._handle_packet(payload[0])
            elif kind == "tx":
                packet = payload[0]
                if not self._is_noisy_packet(packet):
                    self.last_packets.append(("C>S", packet))
                    if self.packet_trace:
                        self._log(f"C>S {json.dumps(packet, ensure_ascii=False)[:500]}", "tx")
            elif kind == "disconnected":
                reason = payload[0]
                was_connected = self.connected
                self.connected = False
                self.joined = False
                self.net = None
                self._clear_players()
                self._set_connecting(False)
                if was_connected:
                    self._log(f"Disconnected: {reason}", "error")
                self._update_status()
                self._mark_dirty()
            elif kind == "error":
                self._log(f"Error: {payload[0]}", "error")
        self._update_status()

    # ------------------------------------------------------------ packets
    @staticmethod
    def _is_noisy_packet(packet):
        return packet.get("type") in ("poses_moving", "poses", "pong", "clock",
                                      "outfits", "name_styles", "wearing")

    def _handle_packet(self, packet):
        kind = packet.get("type")
        if not self._is_noisy_packet(packet):
            self.last_packets.append(("S>C", packet))
            if self.packet_trace:
                self._log(f"S>C {json.dumps(packet, ensure_ascii=False)[:500]}", "rx")
        if kind == "joined":
            self._on_joined(packet)
        elif kind == "block_snapshot_cells":
            self._on_snapshot(packet)
        elif kind == "blocks_changed":
            edits = packet.get("edits") or []
            for edit in edits:
                pos = edit.get("position") or []
                if len(pos) == 3:
                    self._set_overlay(pos[0], pos[1], pos[2], edit.get("state", 0))
            self.revision = packet.get("revision", self.revision)
            self._log(f"Blocks changed: {len(edits)} edit(s), rev {self.revision}", "info")
            self._mark_dirty()
        elif kind == "blocks_rejected":
            self._log(f"Blocks rejected: {packet.get('reason') or packet}", "error")
        elif kind in ("styled_chat", "supporter_chat"):
            self._on_chat(packet)
        elif kind == "join_leave":
            name = packet.get("name") or packet.get("player") or "?"
            joined = bool(packet.get("joined"))
            verb = "joined" if joined else "left"
            realm = packet.get("realm")
            extra = f" ({realm_label(realm)})" if realm else ""
            self._log(f"{name} {verb} the server{extra}", "chat_local")
            self._add_viewport_chat(f"{name} {verb}", JOIN_LEAVE_COLOR,
                                    JOIN_LEAVE_SHADOW)
            if not joined and isinstance(name, str):
                # Official `join_leave` carries only the name; remove stale
                # remote positions immediately, before the next roster arrives.
                wanted = name.casefold()
                for pid in [pid for pid, entry in self.players.items()
                            if str(entry.get("name", "")).casefold() == wanted]:
                    self.players.pop(pid, None)
                self.roster = [entry for entry in self.roster
                               if not (isinstance(entry, dict)
                                       and str(entry.get("name", "")).casefold() == wanted)]
                self._mark_dirty()
        elif kind == "death_notice":
            text = packet.get("text") or packet.get("message")
            if not text:
                text = json.dumps(packet, ensure_ascii=False)[:200]
            self._log(f"Death: {text}", "warn")
        elif kind in ("roster", "friends", "friends_page"):
            self._on_social(kind, packet)
        elif kind in ("poses", "poses_moving"):
            motions = packet.get("motions") or []
            for index, player in enumerate(packet.get("players") or []):
                motion = motions[index] if index < len(motions) else None
                self._on_pose(player, motion)
            self._mark_dirty()
        elif kind in ("vehicles", "vehicle_news"):
            for vehicle in packet.get("vehicles") or []:
                if isinstance(vehicle, dict) and vehicle.get("id") is not None:
                    self.vehicles[str(vehicle["id"])] = vehicle
        elif kind in ("vehicle_placed", "vehicle_moved"):
            vid = packet.get("id")
            if vid is not None:
                key = str(vid)
                vehicle = self.vehicles.setdefault(key, {"id": vid, "state": {}})
                state = packet.get("state")
                if isinstance(state, dict):
                    vehicle["state"] = state
        elif kind == "vehicle_taken":
            vid = packet.get("id")
            if vid is not None:
                self.vehicles.pop(str(vid), None)
        elif kind == "vehicle_ride":
            if packet.get("ok") is False:
                self.riding_vehicle = None
        elif kind == "outfits":
            for player in packet.get("players") or []:
                if isinstance(player, dict) and player.get("id"):
                    entry = self.players.setdefault(player["id"], {})
                    if isinstance(player.get("outfit"), dict):
                        entry["outfit"] = player["outfit"]
                        entry["look"] = player["outfit"].get("look")
            self._mark_dirty()
        elif kind == "name_styles":
            for player in packet.get("players") or []:
                if isinstance(player, dict) and player.get("id"):
                    self.name_styles[player["id"]] = player.get("style", "plain")
            self._mark_dirty()
        elif kind == "wearing":
            for player in packet.get("players") or []:
                if isinstance(player, dict) and player.get("id"):
                    self.wearing[player["id"]] = player.get("cape")
        elif kind == "progress":
            self._on_progress(packet)
        elif kind == "progress_saved":
            self._log("Progress saved.", "ok")
        elif kind in ("progress_rejected", "profile_reset_rejected", "test_realm_rejected"):
            self._log(f"{kind}: {packet.get('reason') or json.dumps(packet, ensure_ascii=False)[:200]}", "error")
        elif kind in ("realms", "dimension_directory", "dimension_entries"):
            self._on_realms(kind, packet)
        elif kind == "error":
            self._log(f"Server error: {packet.get('message', 'error')}", "error")
        elif kind == "update_required":
            self._log(f"Server requires another build: {packet}", "error")
        elif kind == "operator":
            self.operator = bool(packet.get("op"))
            self._log(f"Operator: {self.operator}", "dim")
        elif kind == "game_mode":
            self.game_mode = packet.get("mode") or "creative"
            self._log(f"Game mode: {self.game_mode}", "dim")
        elif kind == "clock":
            self.clock = packet.get("clock") or {}
        elif kind == "vitals":
            self.vitals = packet
        elif kind == "pong":
            pass
        elif kind == "welcome":
            pass

    def _on_joined(self, packet):
        realm = packet.get("realm")
        if isinstance(realm, dict):
            self.realm = realm
        self.joined = True
        self.joined_info = packet
        self.revision = packet.get("revision", 0)
        self.editable = bool(packet.get("editable", False))
        # Never carry remote positions from the lobby/previous realm: a stale
        # entry would render as a ghost until that player sends a fresh pose.
        self._clear_players()
        self.last_pose = 0.0
        seed = packet.get("seed")
        terrain_id = packet.get("terrain")
        if seed is not None:
            self.hall_mode = False
            self._set_terrain(seed, terrain_id if terrain_id is not None else 8,
                              reset_pos=True)
        else:
            self.hall_mode = True
            self._clear_world()
            self.spawn = list(HALL_SPAWN)
            self.pos = list(self.spawn)
            self.vel = [0.0, 0.0, 0.0]
            self.on_ground = True
            self._col_cache.clear()
        label = realm_label(self.realm)
        extra = f"seed {seed} terrain {terrain_id}" if seed is not None else "no seed"
        self._log(f"Joined {label} — {extra}, rev {self.revision}, editable {self.editable}", "ok")
        self._set_terrain_label()
        # Broadcast our pose immediately on realm entry instead of waiting for
        # the next 10 Hz tick; peers then get an accurate motion frame at once.
        self._send_pose()
        self.last_pose = time.monotonic()
        self._mark_dirty()

    def _on_snapshot(self, packet):
        payload = packet.get("cells") or ""
        try:
            cells = decode_cells_base64(payload)
        except CellsError as exc:
            self._log(f"Snapshot: {exc}", "error")
            return
        self._clear_world()
        for cell in cells:
            self._set_overlay(cell.x, cell.y, cell.z, cell.state)
        self.revision = packet.get("revision", self.revision)
        complete = packet.get("complete")
        self._log(f"Snapshot: {len(cells)} edited cells, rev {self.revision}, complete={complete}", "info")
        self._mark_dirty()

    def _on_chat(self, packet):
        sender = packet.get("from") or {}
        if not isinstance(sender, dict):
            sender = {}
        name = sender.get("name") or packet.get("name") or ""
        text = packet.get("text")
        if not isinstance(text, str):
            text = json.dumps(packet, ensure_ascii=False)[:300]
        style = packet.get("style") or "plain"
        channel = "friends" if packet.get("friends") else ("global" if packet.get("global") else "world")
        own = bool(self.session and sender.get("id") == self.session.player_id)
        if not name:
            self._log(text, "info")
            self._add_viewport_chat(text)
        else:
            prefix = f"[{channel}] " if channel != "world" else ""
            self._log(f"{prefix}{name}: {text}", "chat_self" if own else "chat")
            self._add_viewport_chat(f"{prefix}{name}: {text}")

    def _on_social(self, kind, packet):
        entries = packet.get("players") or packet.get("friends") or packet.get("entries") or []
        if kind == "roster":
            self.roster = []
            listed = set()
            for entry in entries:
                if isinstance(entry, dict):
                    pid = entry.get("id")
                    if pid:
                        self.roster.append(entry)
                        listed.add(pid)
                        player = self.players.setdefault(pid, {})
                        player.update({k: v for k, v in entry.items() if k != "outfit"})
                        if isinstance(entry.get("outfit"), dict):
                            player["outfit"] = entry["outfit"]
                        # A roster snapshot is authoritative for membership:
                        # drop positions of players who left or are elsewhere.
                        if (self.realm and isinstance(entry.get("realm"), dict)
                                and entry["realm"] != self.realm):
                            player.pop("position", None)
                            player.pop("motion_info", None)
            for pid in [pid for pid in self.players if pid not in listed]:
                self.players.pop(pid, None)
            self._log(f"Roster: {len(self.roster)} player(s)", "dim")
        elif kind == "friends":
            self.friends = []
            for entry in entries:
                if isinstance(entry, dict):
                    self.friends.append(entry)
        elif kind == "friends_page":
            self.friends = []
            for entry in entries:
                if isinstance(entry, dict):
                    self.friends.append(entry)
        if entries:
            self._mark_dirty()

    def _on_pose(self, player, motion=None):
        if not isinstance(player, dict):
            return
        pid = player.get("id")
        if not pid:
            return
        entry = self.players.setdefault(pid, {})
        if player.get("position") is not None:
            entry["position"] = player.get("position")
        if player.get("yaw") is not None:
            entry["yaw"] = player.get("yaw")
        if player.get("name") and not entry.get("name"):
            entry["name"] = player["name"]
        if self.realm is not None:
            entry["realm"] = self.realm
        entry["last_seen"] = time.monotonic()
        if motion is not None:
            entry["motion"] = motion
            try:
                entry["motion_info"] = unpack_motion(motion)
            except Exception:
                entry["motion_info"] = None
        else:
            entry["motion"] = None
            entry["motion_info"] = None

    def _on_progress(self, packet):
        index = packet.get("index")
        total = packet.get("total")
        data = packet.get("data", "")
        if not isinstance(index, int) or not isinstance(total, int):
            return
        if total <= 0:
            self.progress_pages.clear()
            self.progress_total = 0
            self.profile = None
            self._log("Progress: empty sentinel (new account).", "dim")
            return
        if total != self.progress_total or index == 0:
            self.progress_pages.clear()
            self.progress_total = total
        self.progress_pages[index] = data
        if len(self.progress_pages) < total:
            return
        try:
            profile = decode_progress_pages(self.progress_pages, total)
        except Exception as exc:
            self._log(f"Progress decode failed: {exc}", "error")
            return
        self.profile = profile or None
        if self.profile is None:
            self._log("Progress: empty sentinel.", "dim")
            return
        self._apply_profile_summary()

    def _apply_profile_summary(self):
        profile = self.profile or {}
        inv = profile.get("inventory") if isinstance(profile.get("inventory"), dict) else {}
        main = inv.get("main") if isinstance(inv.get("main"), list) else []
        sel = inv.get("sel", 0)
        held = None
        if isinstance(sel, int) and 0 <= sel < len(main):
            held = main[sel]
        if isinstance(held, dict) and isinstance(held.get("id"), int):
            self.held_item = held["id"]
            self.outfit["held"] = {"id": held["id"]}
            if held.get("data") is not None:
                self.outfit["held"]["data"] = held["data"]
            if held.get("mat") is not None:
                self.outfit["held"]["mat"] = held["mat"]
            if held.get("trim") is not None:
                self.outfit["held"]["trim"] = held["trim"]
        health = profile.get("health")
        mana = profile.get("mana")
        location = profile.get("location")
        self._log(f"Progress loaded: health={health} mana={mana} "
                  f"inventory={len(main)} slots, selected={sel} held={item_label(self.held_item)}", "ok")
        if location is not None:
            self._log(f"  location: {json.dumps(location, ensure_ascii=False)[:240]}", "dim")

    def _on_realms(self, kind, packet):
        if kind == "realms":
            dims = packet.get("dimensions") or packet.get("realms") or []
            self.server_realms = dims
            self._log(f"Realms: {', '.join(str(x) for x in dims[:12]) or '(none)'}", "info")
        elif kind == "dimension_directory":
            dims = packet.get("dimensions") or []
            self.dimension_directory = dims
            self._log(f"Dimension directory: {len(dims)} entries", "info")
        elif kind == "dimension_entries":
            dims = packet.get("dimensions") or []
            self.dimension_entries = dims
            self._log(f"Dimension entries: {len(dims)} entries", "info")

    # -------------------------------------------------------- world state
    def _set_terrain(self, seed, terrain_id, reset_pos=False):
        seed_int = int(seed) if isinstance(seed, int) else 42
        folded = fold_seed(seed_int)
        tid = int(terrain_id or 8)
        if (self.loaded_seed != seed_int or self.loaded_terrain != tid
                or self.terrain.seed != folded):
            self.terrain = Terrain(folded, tid)
            self.loaded_seed = seed_int
            self.loaded_terrain = tid
            self.spawn = self.terrain.spawn_position(self.bounds)
            self._col_cache.clear()
            self._clear_world()
            if reset_pos or not self.joined:
                self.pos = list(self.spawn)
                self.vel = [0.0, 0.0, 0.0]
                self.on_ground = False
                self._mark_dirty()

    def _clear_world(self):
        self.overlay.clear()
        self.column_edits.clear()
        self._col_cache.clear()

    def _set_overlay(self, x, y, z, state):
        x, y, z, state = int(x), int(y), int(z), int(state)
        self.overlay[(x, y, z)] = state
        self.column_edits.setdefault((x, z), {})[y] = state
        for ox in (-1, 0, 1):
            for oz in (-1, 0, 1):
                self._col_cache.pop((x + ox, z + oz), None)

    def _set_terrain_label(self):
        seed = getattr(self.terrain, "seed", 0)
        self.root.title(f"Pebble Minimal GUI Client — {self.loaded_seed} ({seed})")

    # ------------------------------------------------------------- poses
    def _action_state(self):
        return {
            **self.flags,
            "on_ground": self.on_ground,
            "swim": self.flags["swim"] or self.in_water,
            "in_water": self.in_water,
            "swinging": self.swing_timer > 0,
            "swing_progress": self.swing_progress,
            "use": self.flags["use"],
            "action": self.action,
            "moving": self.moving,
            "dead": self.dead,
            "held": self.outfit.get("held"),
            "held_item": self.held_item,
            "swing_counter": self.swing_counter,
            "hurt_counter": self.hurt_counter,
        }

    def _compute_action(self):
        moving = ("w" in self.keys_down or "a" in self.keys_down
                  or "s" in self.keys_down or "d" in self.keys_down)
        sprinting = self.flags["sprint"] or "shift_l" in self.keys_down or "shift_r" in self.keys_down
        if self.swing_timer > 0:
            return "swing"
        if self.flags["sit"]:
            return "sit"
        if self.flags["block"]:
            return "block"
        if self.flags["use"]:
            return "use"
        if self.in_water or self.flags["swim"]:
            return "swim"
        if self.flags["fly"]:
            return "fly"
        if self.flags["crawl"]:
            return "crawl"
        if self.flags["climb"]:
            return "climb"
        if self.flags["glide"]:
            return "glide"
        if self.flags["ride"]:
            return "ride"
        if not self.on_ground:
            return "jump"
        if self.flags["sneak"]:
            return "sneak"
        if moving and sprinting:
            return "sprint"
        if moving:
            return "walk"
        return "idle"

    def _send_pose(self):
        if not (self.connected and self.joined and self.net):
            return
        self.action = self._compute_action()
        wire_pos = self.bounds.pose_to_wire(self.pos)
        state = self._action_state()
        state["sprint"] = self.flags["sprint"] or "shift_l" in self.keys_down or "shift_r" in self.keys_down
        state["action"] = self.action
        state["swing_progress"] = self.swing_progress
        motion = (self.motion_override if self.motion_override is not None
                  else pack_motion(state, self.world_time * 1000.0, self.pitch))
        self.net.pose(wire_pos, self.yaw, motion)

    def _update_player(self, dt):
        if dt <= 0:
            return
        self.world_time += dt
        self.anim_tick = (self.anim_tick + 1) & 0xFFFF
        if self.swing_timer > 0:
            self.swing_timer = max(0.0, self.swing_timer - dt)
            self.swing_progress = int((1.0 - min(1.0, self.swing_timer / 0.35)) * 255)
            self._mark_dirty()
        self.action = self._compute_action()

        # camera/movement basis
        forward_x, forward_z = -math.sin(self.yaw), -math.cos(self.yaw)
        right_x, right_z = math.cos(self.yaw), -math.sin(self.yaw)
        ix = iz = 0.0
        if "w" in self.keys_down:
            ix += forward_x
            iz += forward_z
        if "s" in self.keys_down:
            ix -= forward_x
            iz -= forward_z
        if "d" in self.keys_down:
            ix += right_x
            iz += right_z
        if "a" in self.keys_down:
            ix -= right_x
            iz -= right_z
        mag = math.hypot(ix, iz)
        if mag > 0:
            ix /= mag
            iz /= mag
        if self.flags["sit"]:
            ix = iz = 0.0

        sprinting = self.flags["sprint"] or "shift_l" in self.keys_down or "shift_r" in self.keys_down
        col_x = int(math.floor(self.pos[0]))
        col_z = int(math.floor(self.pos[2]))
        col = self._column(col_x, col_z)
        water_col = col[2]
        if water_col and self.pos[1] <= SEA_LEVEL + 1.02:
            self.in_water = True
        else:
            self.in_water = False
        if self.flags["swim"] and water_col:
            self.in_water = True
        swimming = self.in_water

        if self.flags["fly"]:
            speed = (9.0 if sprinting else 6.5) * self.speed_mult
            vertical = 0.0
            if "space" in self.keys_down:
                vertical += 1.0
            if "control_l" in self.keys_down or "control_r" in self.keys_down:
                vertical -= 1.0
            self.vel = [ix * speed, vertical * speed, iz * speed]
            self.on_ground = False
            self.jump_requested = False
        elif swimming:
            speed = 2.6 * self.speed_mult
            vertical = 0.0
            if "space" in self.keys_down:
                vertical = 1.0
            if "control_l" in self.keys_down or "control_r" in self.keys_down:
                vertical = -1.0
            self.vel[0] = ix * speed
            self.vel[2] = iz * speed
            if vertical:
                self.vel[1] = vertical * 2.2
            else:
                target_y = SEA_LEVEL + 0.25
                self.vel[1] = max(-2.5, min(2.5, (target_y - self.pos[1]) * 5.0))
            self.on_ground = False
            self.jump_requested = False
        else:
            if self.flags["sneak"]:
                base_speed = 1.5
            elif self.flags["crawl"]:
                base_speed = 1.0
            elif self.flags["climb"]:
                base_speed = 2.0
            elif self.flags["glide"]:
                base_speed = 3.0
            elif self.flags["ride"]:
                base_speed = 5.0
            elif sprinting:
                base_speed = 5.8
            else:
                base_speed = 4.3
            speed = base_speed * self.speed_mult
            self.vel[0] = ix * speed
            self.vel[2] = iz * speed
            self.vel[1] -= 24.0 * dt
            if self.jump_requested and self.on_ground:
                self.vel[1] = 8.2
                self.on_ground = False
            self.jump_requested = False
            # simple heightfield step collision
            nx = self.pos[0] + self.vel[0] * dt
            nz = self.pos[2] + self.vel[2] * dt
            nx %= self.bounds.size_x
            nz %= self.bounds.size_z
            nground = self._column_ground(int(math.floor(nx)), int(math.floor(nz)))
            if nground > 0.0 and nground > self.pos[1] + 1.1:
                self.vel[0] = 0.0
                self.vel[2] = 0.0
            else:
                self.pos[0], self.pos[2] = nx, nz

        if self.flags["fly"] or swimming:
            self.pos[0] = (self.pos[0] + self.vel[0] * dt) % self.bounds.size_x
            self.pos[2] = (self.pos[2] + self.vel[2] * dt) % self.bounds.size_z
            self.pos[1] += self.vel[1] * dt
            self.pos[1] = max(0.0, min(float(self.bounds.max_y), self.pos[1]))
        else:
            self.pos[1] += self.vel[1] * dt
            # recompute ground at current column in case of edits
            cx, cz = int(math.floor(self.pos[0])), int(math.floor(self.pos[2]))
            g = self._column_ground(cx, cz)
            if g > 0.0 and self.pos[1] <= g:
                self.pos[1] = g
                self.vel[1] = 0.0
                self.on_ground = True
            else:
                self.on_ground = False

        if self.flags["climb"] and ("w" in self.keys_down or "space" in self.keys_down):
            self.pos[1] = min(float(self.bounds.max_y), self.pos[1] + 2.0 * dt)
            self.on_ground = False
        if self.pos[1] < -10:
            self.pos = list(self.spawn)
            self.vel = [0.0, 0.0, 0.0]
        self.pos[0] %= self.bounds.size_x
        self.pos[2] %= self.bounds.size_z
        if self.pos[1] > self.bounds.max_y:
            self.pos[1] = float(self.bounds.max_y)
        # Match the official encoder's smoothed speed bit: a player glued to a
        # minecart (or sitting) sends the ordinary idle motion; only real
        # horizontal movement sets MOTION_FLAG_MOVING.
        self.moving = (math.hypot(self.vel[0], self.vel[2]) > 0.5
                       and not self.flags["sit"] and not self.flags["ride"])
        if ix or iz or not self.on_ground or self.swing_timer > 0:
            self._mark_dirty()

    # --------------------------------------------------------- actions
    def _set_flag(self, name, value=None):
        if name == "stand":
            name = "sit"
            value = False
        if name == "wave":
            self.swing_timer = 0.35
            self.swing_progress = 0
            self.swing_counter = (self.swing_counter + 1) & 0xFF
            self._log("Wave / swing.", "info")
            self._send_pose()
            self._mark_dirty()
            return
        if name not in self.flags:
            self._log(f"Unknown action: {name}", "error")
            return
        if value is None:
            value = not self.flags[name]
        self.flags[name] = bool(value)
        if name == "sit" and value:
            self.vel[0] = self.vel[2] = 0.0
        if name == "fly":
            self.vel[1] = 0.0
            self.on_ground = False
        if name == "sit" and value:
            self.cmd_entry.focus_set()
        self._log(f"{name}: {'on' if self.flags[name] else 'off'}", "info")
        self.action = self._compute_action()
        self._update_toggle_buttons()
        self._send_pose()
        self._mark_dirty()

    def _toggle_action(self, name):
        self._set_flag(name)

    def _update_toggle_buttons(self):
        for name, button in self.toggle_buttons.items():
            active = self.flags.get(name, False)
            text_color = "white" if active else FG
            if active:
                button.configure(bg=ACTIVE_BG, fg=text_color, relief="sunken")
            else:
                button.configure(bg="#232a34", fg=text_color, relief="groove")
        self._update_status()

    # ------------------------------------------------------------ outfit
    def send_outfit(self):
        if self.connected and self.net:
            self.outfit["look"] = self.look
            ok = self.net.send({"type": "outfit", "outfit": dict(self.outfit)})
            if ok:
                self._log(f"Outfit sent: look={self.look} held={self.outfit.get('held')}", "dim")

    # ---------------------------------------------------------- command UX
    def _send_command(self, _event=None):
        text = self.cmd_var.get()
        self.cmd_var.set("")
        text = text.strip()
        if not text:
            return
        self.last_command_history.append(text)
        self.history_index = len(self.last_command_history)
        self._log(f"> {text}", "cmd")
        self.execute_command(text)

    def _history_up(self, _event=None):
        if not self.last_command_history:
            return "break"
        self.history_index = max(0, self.history_index - 1)
        self.cmd_var.set(self.last_command_history[self.history_index])
        self.cmd_entry.icursor("end")
        return "break"

    def _history_down(self, _event=None):
        if not self.last_command_history:
            return "break"
        self.history_index = min(len(self.last_command_history), self.history_index + 1)
        self.cmd_var.set("" if self.history_index >= len(self.last_command_history)
                         else self.last_command_history[self.history_index])
        self.cmd_entry.icursor("end")
        return "break"

    def execute_command(self, line):
        if line.startswith("."):
            self._run_dot_command(line[1:].lstrip())
        elif line.startswith("/"):
            # Forward slash text as a chat line; server-side slash handling is
            # outside the client.  Dot commands are local and never sent.
            self._send_chat(line, global_chat=True, friends=False)
        else:
            self._send_chat(line, global_chat=False, friends=False)

    def _send_chat(self, text, global_chat=False, friends=False):
        if not (self.connected and self.net):
            self._log("Not connected; chat not sent.", "error")
            return
        if not text:
            return
        ok = self.net.chat(text, global_chat=global_chat, friends=friends, look=self.look)
        if ok:
            channel = "friends" if friends else ("global" if global_chat else "world")
            self._log(f"[{channel}] sent: {text}", "dim")

    def _run_dot_command(self, command_line):
        command_line = command_line.strip()
        if not command_line:
            return
        try:
            name, _, rest = command_line.partition(" ")
            name = name.lower()
            rest = rest.strip()
            handler = getattr(self, f"_cmd_{name}", None)
            if handler is None:
                self._log(f"Unknown command .{name} — try .help", "error")
                return
            handler(rest)
        except Exception as exc:
            self._log(f"Command error: {exc}", "error")

    # Each _cmd_* receives the raw remainder after the command token.
    def _cmd_help(self, rest):
        lines = [
            "CONSOLE COMMANDS (plain text = world chat):",
            "  .help                         this list",
            "  .connect [addr] / .disconnect",
            "  .join home|hall|player <name>|owner <id>|dimension <key>",
            "  .realms / .roster / .dims / .where",
            "  .chat <text>  .gchat <text>  .fchat <text>   (world/global/friends)",
            "  .say <text>                   local echo only",
            "  .sit [on|off] .stand .swim .sneak .fly .sprint",
            "  .crawl .climb .glide .ride .block .use .wave",
            "  .action <name> [on|off]  .actions",
            "  .pose <x> <y> <z> [yaw]  .spawn  .yaw <deg|rad>",
            "  .speed <1-20>  .motion <u64|auto>",
            "  .look [u32]  .outfit  .held <id>  .armor <0-3> <id|clear>",
            "  .cape <none|plain|gold|pebble>  .left [on|off]",
            "  .block <name|state>  .place <x> <y> <z> [state]  .break x y z",
            "  .set <x> <y> <z> <state>  .palette",
            "  .progress  .inv  .save  .vitals",
            "  .raw <json>  .ping  .packets [on|off|last [n]]",
            "  .state  .token <token>  .name <name[:password]>  .password <pw|clear>  .clear",
            "KEYS: WASD move, drag mouse look, Space jump/up, Ctrl down, Shift sprint,",
            "      F fly, Z sit, X swim, C sneak, G crawl, H climb, J glide, K ride,",
            "      V wave, Q block, E use, R respawn, Esc focus console.",
        ]
        for line in lines:
            self._log(line, "info")

    def _cmd_connect(self, rest):
        if rest:
            self.server_var.set(rest)
        self._connect()

    def _cmd_disconnect(self, rest):
        self._disconnect()

    def _cmd_clear(self, rest):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _cmd_token(self, rest):
        if rest:
            self.token_var.set(rest)
            self.token_owner = None
            self._log("Reconnect token field updated.", "dim")
        else:
            self._log("Token field is set." if self.token_var.get() else "Token field is empty.", "dim")

    def _cmd_password(self, rest):
        if rest.lower() in ("", "clear", "none"):
            self.password_var.set("")
            self._log("Password field cleared." if rest else "Password field is empty.", "dim")
        else:
            self.password_var.set(rest)
            self._log("Password field updated.", "dim")

    def _cmd_name(self, rest):
        if rest:
            typed, _password = parse_name_credentials(rest)
            if (self.token_owner and typed
                    and typed.casefold() != self.token_owner.casefold()):
                self.token_var.set("")
                self.token_owner = None
                self._log("Cleared reconnect token for the new account name.", "dim")
            self.name_var.set(rest)
            self._log(f"Name field set to {typed}.", "dim")

    def _cmd_say(self, rest):
        if rest:
            self._log(rest, "info")
            self._add_viewport_chat(rest)

    def _cmd_chat(self, rest):
        self._send_chat(rest, global_chat=False)

    def _cmd_gchat(self, rest):
        self._send_chat(rest, global_chat=True)

    def _cmd_fchat(self, rest):
        self._send_chat(rest, global_chat=False, friends=True)

    def _resolve_player_id(self, name):
        wanted = name.casefold()
        for source in (self.roster, self.friends):
            for entry in source:
                if isinstance(entry, dict) and str(entry.get("name", "")).casefold() == wanted:
                    return entry.get("id")
        for pid, entry in self.players.items():
            if str(entry.get("name", "")).casefold() == wanted:
                return pid
        return None

    def _cmd_join(self, rest):
        if not rest or rest.lower() == "home":
            owner = self.session.player_id if self.session else ""
            realm = realm_home(owner)
        elif rest.lower() == "hall":
            realm = realm_hall()
        elif rest.lower().startswith("owner "):
            realm = realm_home(rest[6:].strip())
        elif rest.lower().startswith("dimension "):
            realm = realm_dimension(rest[10:].strip())
        elif rest.lower().startswith("dim "):
            realm = realm_dimension(rest[4:].strip())
        elif rest.startswith("book-"):
            realm = realm_dimension(rest)
        elif rest.lower().startswith("player "):
            target = rest[7:].strip()
            pid = self._resolve_player_id(target)
            if not pid:
                self._log(f"Unknown player: {target}", "error")
                return
            realm = realm_home(pid)
        else:
            pid = self._resolve_player_id(rest)
            if pid:
                realm = realm_home(pid)
            else:
                dim = None
                for entry in self.dimension_directory + self.dimension_entries:
                    if isinstance(entry, dict) and (str(entry.get("key")) == rest
                                                    or str(entry.get("title", "")).casefold() == rest.casefold()):
                        dim = entry.get("key")
                        break
                if dim:
                    realm = realm_dimension(dim)
                else:
                    self._log(f"Unknown realm: {rest}. Try .join hall, .join home, .roster, or .realms.", "error")
                    return
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        self._clear_players()
        self.net.join(realm)
        self.joined = False
        self.realm = realm
        self._log(f"Joining {realm_label(realm)}...", "info")
        self._mark_dirty()

    def _cmd_realms(self, rest):
        if self.connected and self.net:
            self.net.send({"type": "list_realms"})
        self._log(f"Known realms: {', '.join(str(x) for x in self.server_realms[:20]) or '(none yet)'}", "info")
        if self.dimension_directory:
            titles = [f"{d.get('title', d.get('key'))} [{d.get('key')}]"
                      for d in self.dimension_directory if isinstance(d, dict)]
            self._log("Dimensions: " + "; ".join(titles[:12]), "dim")

    def _cmd_dims(self, rest):
        entries = self.dimension_directory + self.dimension_entries
        if not entries:
            self._log("No dimensions cached yet; .realms requests them.", "dim")
            return
        for entry in entries[:30]:
            if isinstance(entry, dict):
                self._log(f"  {entry.get('key', '?')} — {entry.get('title', '?')}", "info")
            else:
                self._log(f"  {entry}", "info")

    def _cmd_roster(self, rest):
        if not self.roster:
            self._log("Roster is empty or not received yet.", "dim")
            return
        for entry in self.roster:
            if isinstance(entry, dict):
                pid = entry.get("id", "?")
                realm = entry.get("realm")
                self._log(f"  {entry.get('name', '?')}  {str(pid)[:12]}…  "
                          f"{realm_label(realm) if realm else '-'}", "info")

    def _cmd_where(self, rest):
        realm = self.realm or (realm_home(self.session.player_id) if self.session else None)
        self._log(f"Realm: {realm_label(realm) if realm else 'offline'}", "info")
        self._log(f"Position: x={self.pos[0]:.2f} y={self.pos[1]:.2f} z={self.pos[2]:.2f}  "
                  f"yaw={self.yaw:.3f} pitch={self.pitch:.3f}", "info")
        self._log(f"Action: {self.action} | flags: {self._active_flags_text()}", "dim")

    def _cmd_pose(self, rest):
        parts = rest.replace(",", " ").split()
        if len(parts) < 3:
            self._log("Usage: .pose <x> <y> <z> [yaw]", "error")
            return
        try:
            x, y, z = (float(parts[0]), float(parts[1]), float(parts[2]))
            yaw = float(parts[3]) if len(parts) > 3 else self.yaw
        except ValueError:
            self._log("Usage: .pose <x> <y> <z> [yaw] (numbers)", "error")
            return
        self.pos = [x, y, z]
        self.vel = [0.0, 0.0, 0.0]
        self.on_ground = False
        self.yaw = yaw
        self._log(f"Posed to ({x:.2f}, {y:.2f}, {z:.2f}) yaw={yaw:.3f}", "info")
        self._send_pose()
        self._mark_dirty()

    def _cmd_tp(self, rest):
        self._cmd_pose(rest)

    def _cmd_spawn(self, rest):
        self.pos = list(self.spawn)
        self.vel = [0.0, 0.0, 0.0]
        self.on_ground = False
        self._log(f"Respawned at ({self.pos[0]:.1f}, {self.pos[1]:.1f}, {self.pos[2]:.1f})", "info")
        self._send_pose()
        self._mark_dirty()

    def _cmd_yaw(self, rest):
        rest = rest.strip()
        if not rest:
            self._log(f"yaw = {self.yaw:.4f} rad ({math.degrees(self.yaw):.1f} deg)", "info")
            return
        try:
            if rest.endswith("d"):
                self.yaw = math.radians(float(rest[:-1])) % (2 * math.pi)
            else:
                self.yaw = float(rest) % (2 * math.pi)
        except ValueError:
            self._log("Usage: .yaw <radians|deg d>", "error")
            return
        self._log(f"yaw = {self.yaw:.4f} rad", "info")
        self._mark_dirty()

    def _cmd_speed(self, rest):
        try:
            value = float(rest)
            if not 0.1 <= value <= 20:
                raise ValueError
        except ValueError:
            self._log(f"Speed multiplier: {self.speed_mult:g} (use 0.1-20)", "info")
            return
        self.speed_mult = value
        self._log(f"Speed multiplier set to {value:g}x.", "ok")

    def _cmd_motion(self, rest):
        if rest.lower() in ("", "auto", "clear"):
            self.motion_override = None
            self._log("Motion: automatic packed state.", "info")
            return
        try:
            value = int(rest, 0)
            if not 0 <= value < 2 ** 64:
                raise ValueError
        except ValueError:
            self._log("Usage: .motion <u64|auto>", "error")
            return
        self.motion_override = value
        self._log(f"Motion override: 0x{value:016x}", "info")

    def _cmd_actions(self, rest):
        self._log("Active: " + self._active_flags_text(), "info")
        self._log(f"Action={self.action} speed={self.speed_mult:g}x "
                  f"mode={'fly' if self.flags['fly'] else 'walk'} "
                  f"water={self.in_water} ground={self.on_ground}", "dim")

    def _active_flags_text(self):
        active = [k for k, v in self.flags.items() if v]
        if self.in_water:
            active.append("in_water")
        return ", ".join(active) if active else "none"

    def _cmd_action(self, rest):
        parts = rest.split()
        if not parts:
            self._log("Usage: .action <" + "|".join(list(self.flags) + ["wave"]) + "> [on|off]", "error")
            return
        name = parts[0].lower()
        value = None
        if len(parts) > 1:
            arg = parts[1].lower()
            if arg in ("on", "1", "true", "yes"):
                value = True
            elif arg in ("off", "0", "false", "no"):
                value = False
            else:
                self._log("Use on or off.", "error")
                return
        self._set_flag(name, value)

    def _cmd_sit(self, rest):
        self._cmd_action(("sit " + rest).strip())

    def _cmd_stand(self, rest):
        self._set_flag("sit", False)

    def _cmd_swim(self, rest):
        self._cmd_action(("swim " + rest).strip())

    def _cmd_sneak(self, rest):
        self._cmd_action(("sneak " + rest).strip())

    def _cmd_fly(self, rest):
        self._cmd_action(("fly " + rest).strip())

    def _cmd_sprint(self, rest):
        self._cmd_action(("sprint " + rest).strip())

    def _cmd_crawl(self, rest):
        self._cmd_action(("crawl " + rest).strip())

    def _cmd_climb(self, rest):
        self._cmd_action(("climb " + rest).strip())

    def _cmd_glide(self, rest):
        self._cmd_action(("glide " + rest).strip())

    def _cmd_ride(self, rest):
        self._cmd_action(("ride " + rest).strip())

    def _cmd_block(self, rest):
        if not rest:
            self._log(f"Selected block state: {self.selected_block_state} "
                      f"({wire_state_name(self.selected_block_state)})", "info")
            self._cmd_palette("")
            return
        token = rest.lower()
        if token in PALETTE_STATES:
            self.selected_block_state = PALETTE_STATES[token]
        else:
            try:
                self.selected_block_state = int(rest, 0)
            except ValueError:
                self._log(f"Unknown block name/state: {rest}", "error")
                return
        self._log(f"Selected block: {self.selected_block_state} "
                  f"({wire_state_name(self.selected_block_state)})", "ok")

    def _cmd_palette(self, rest):
        for name, state in PALETTE_STATES.items():
            self._log(f"  {name:12s} state={state:5d}  {wire_state_name(state)}", "dim")

    def _cmd_place(self, rest):
        parts = rest.split()
        if len(parts) < 3:
            self._log("Usage: .place <x> <y> <z> [state]", "error")
            return
        try:
            x, y, z = int(parts[0]), int(parts[1]), int(parts[2])
            state = int(parts[3], 0) if len(parts) > 3 else self.selected_block_state
        except ValueError:
            self._log("Usage: .place <x> <y> <z> [state] (integers)", "error")
            return
        self._edit_block(x, y, z, state)

    def _cmd_break(self, rest):
        parts = rest.split()
        if len(parts) != 3:
            self._log("Usage: .break <x> <y> <z>", "error")
            return
        try:
            x, y, z = int(parts[0]), int(parts[1]), int(parts[2])
        except ValueError:
            self._log("Usage: .break <x> <y> <z>", "error")
            return
        self._edit_block(x, y, z, 0)

    def _cmd_set(self, rest):
        parts = rest.split()
        if len(parts) != 4:
            self._log("Usage: .set <x> <y> <z> <state>", "error")
            return
        try:
            x, y, z, state = (int(parts[0]), int(parts[1]), int(parts[2]),
                              int(parts[3], 0))
        except ValueError:
            self._log("Usage: .set <x> <y> <z> <state>", "error")
            return
        self._edit_block(x, y, z, state)

    def _edit_block(self, x, y, z, state):
        if not (self.connected and self.joined and self.net):
            self._log("Not joined to a realm; edit not sent.", "error")
            return
        ok = self.net.edit([(x, y, z, state)], realm=self.realm)
        if ok:
            self.swing_counter = (self.swing_counter + 1) & 0xFF
            self._set_overlay(x, y, z, state)
            self._log(f"Edit sent: ({x}, {y}, {z}) -> state {state} "
                      f"({wire_state_name(state)})", "dim")
            self._mark_dirty()

    def _cmd_outfit(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        self.send_outfit()

    def _cmd_look(self, rest):
        if not rest:
            self._log(f"look={self.look} (0x{self.look & 0xFFFFFFFF:08x}) "
                      f"{json.dumps(unpack_look(self.look), ensure_ascii=False)}", "info")
            return
        try:
            value = int(rest, 0)
            if not 0 <= value <= 0xFFFFFFFF:
                raise ValueError
        except ValueError:
            self._log("Usage: .look [u32]", "error")
            return
        self.look = value
        self.outfit["look"] = value
        self._log(f"look set to {value} (0x{value:08x})", "ok")
        self.send_outfit()

    def _cmd_held(self, rest):
        try:
            item_id = int(rest, 0)
            if not 0 <= item_id <= 65535:
                raise ValueError
        except ValueError:
            self._log("Usage: .held <item-id>", "error")
            return
        self.held_item = item_id
        self.outfit["held"] = {"id": item_id}
        self._log(f"held item set to {item_id} ({item_label(item_id)})", "ok")
        self.send_outfit()

    def _cmd_armor(self, rest):
        parts = rest.split()
        if len(parts) != 2:
            self._log("Usage: .armor <0-3> <item-id|clear>", "error")
            return
        try:
            slot = int(parts[0])
            if not 0 <= slot < 4:
                raise ValueError
        except ValueError:
            self._log("Armor slot must be 0-3.", "error")
            return
        armor = list(self.outfit.get("armor") or [{} for _ in range(4)])
        while len(armor) < 4:
            armor.append({})
        if parts[1].lower() in ("clear", "none", "0", "{}"):
            armor[slot] = {}
        else:
            try:
                item_id = int(parts[1], 0)
                if not 0 <= item_id <= 65535:
                    raise ValueError
            except ValueError:
                self._log("Usage: .armor <0-3> <item-id|clear>", "error")
                return
            armor[slot] = {"id": item_id}
        self.outfit["armor"] = armor[:4]
        self._log(f"Armor slot {slot} set: {armor[slot]}", "ok")
        self.send_outfit()

    def _cmd_cape(self, rest):
        cape = rest.lower().strip()
        if cape not in ("none", "plain", "gold", "pebble"):
            self._log("Usage: .cape <none|plain|gold|pebble>", "error")
            return
        self.cape = cape
        if self.connected and self.net:
            self.net.send({"type": "wearing", "cape": cape})
        self._log(f"Cape: {cape}", "ok")

    def _cmd_left(self, rest):
        value = (not self.outfit.get("left", False)) if not rest else (
            rest.lower() in ("on", "1", "true", "yes"))
        self.outfit["left"] = bool(value)
        self._log(f"left-handed: {self.outfit['left']}", "info")
        self.send_outfit()

    def _cmd_progress(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        self.progress_pages.clear()
        self.progress_total = None
        self.net.send({"type": "get_progress"})
        self._log("Requested progress...", "dim")

    def _cmd_inv(self, rest):
        if not self.profile:
            self._log("No profile loaded yet; try .progress.", "dim")
            return
        inv = self.profile.get("inventory") if isinstance(self.profile.get("inventory"), dict) else {}
        main = inv.get("main") if isinstance(inv.get("main"), list) else []
        sel = inv.get("sel", 0)
        self._log(f"Inventory ({len(main)} slots, selected {sel}):", "info")
        shown = 0
        for index, stack in enumerate(main):
            if isinstance(stack, dict) and stack:
                iid = stack.get("id", "?")
                count = stack.get("n", 1)
                extra = ""
                if stack.get("data") is not None:
                    extra += f" data={stack['data']}"
                if stack.get("mat") is not None:
                    extra += f" mat={stack['mat']}"
                mark = "*" if index == sel else " "
                self._log(f" {mark}{index:2d}: {item_label(iid)} x{count}{extra}", "info")
                shown += 1
                if shown >= 36:
                    break
        if shown == 0:
            self._log("  (empty)", "dim")

    def _cmd_save(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        if self.profile is None:
            self._log("No loaded profile to save; .progress first.", "error")
            return
        try:
            pages = encode_progress_pages(self.profile, "save_progress")
        except Exception as exc:
            self._log(f"Could not encode progress: {exc}", "error")
            return
        for page in pages:
            if not self.net.send(page):
                break
        self._log(f"Queued progress save ({len(pages)} page(s)).", "dim")

    def _cmd_vitals(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        self.net.send({"type": "vitals", "dead": False, "night": False, "placed": 0})
        self._log("Sent vitals (dead=false, night=false).", "dim")

    def _cmd_raw(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        try:
            packet = json.loads(rest)
            if not isinstance(packet, dict) or "type" not in packet:
                raise ValueError("must be a JSON object with a type field")
        except Exception as exc:
            self._log(f"Invalid raw JSON: {exc}", "error")
            return
        if self.net.send(packet):
            self._log(f"Raw send: {json.dumps(packet, ensure_ascii=False)[:300]}", "dim")

    def _cmd_ping(self, rest):
        if not (self.connected and self.net):
            self._log("Not connected.", "error")
            return
        nonce = random.getrandbits(63)
        self.net.send({"type": "ping", "nonce": nonce})
        self._log(f"Ping nonce {nonce} sent.", "dim")

    def _cmd_packets(self, rest):
        arg = rest.strip().lower()
        if arg in ("on", "1", "true"):
            self.packet_trace = True
            self._log("Packet trace on (incoming frames shown in console).", "ok")
            return
        if arg in ("off", "0", "false"):
            self.packet_trace = False
            self._log("Packet trace off.", "info")
            return
        if arg.startswith("last"):
            parts = arg.split()
            try:
                n = int(parts[1]) if len(parts) > 1 else 12
            except ValueError:
                n = 12
            if not self.last_packets:
                self._log("No packets yet.", "dim")
                return
            for direction, packet in list(self.last_packets)[-max(1, n):]:
                self._log(f"{direction} {json.dumps(packet, ensure_ascii=False)[:600]}", "rx")
            return
        self._log(f"Packet trace: {'on' if self.packet_trace else 'off'}; "
                  f"{len(self.last_packets)} recent frame(s). Use .packets on|off|last [n]", "info")

    def _cmd_state(self, rest):
        info = {
            "connected": self.connected,
            "joined": self.joined,
            "player": (self.session.player_name if self.session else None),
            "player_id": (self.session.player_id if self.session else None),
            "realm": self.realm,
            "revision": self.revision,
            "pos": [round(v, 3) for v in self.pos],
            "yaw": round(self.yaw, 4),
            "pitch": round(self.pitch, 4),
            "action": self.action,
            "flags": {k: v for k, v in self.flags.items() if v},
            "in_water": self.in_water,
            "on_ground": self.on_ground,
            "speed": self.speed_mult,
            "look": self.look,
            "held": self.held_item,
            "overlay": len(self.overlay),
            "players_known": len(self.players),
            "dimensions": len(self.dimension_directory),
        }
        self._log(json.dumps(info, ensure_ascii=False, indent=1), "info")

    # ----------------------------------------------------------- viewport
    def _column(self, x, z):
        x, z = int(x), int(z)
        key = (x, z)
        info = self._col_cache.get(key)
        if info is None:
            if self.hall_mode:
                info = hall_column(x, z, self.column_edits.get((x, z)))
            else:
                info = self.terrain.column_info(x, z, self.column_edits)
            self._col_cache[key] = info
            if len(self._col_cache) > 40000:
                self._col_cache.clear()
        return info

    def _column_ground(self, x, z):
        """Ground height for movement: top of solid column or water surface."""
        top, block, water = self._column(x, z)
        if water:
            return SEA_LEVEL + 1.0
        if self.hall_mode and block == AIR:
            return 0.0
        return top + 1.0

    def _update_status(self, now=None):
        if self.connecting:
            text = "Connecting..."
            bg, fg = "#4a3b12", WARN_COLOR
        elif self.connected:
            who = self.session.player_name if self.session else "?"
            realm = realm_label(self.realm) if self.realm else "lobby"
            rev = f" rev {self.revision}" if self.joined else ""
            text = f"Online: {who} | {realm}{rev}"
            bg, fg = "#10351f", OK_COLOR
        else:
            text = "Offline"
            bg, fg = "#35201b", WARN_COLOR
        if self.status_var.get() != text:
            self.status_var.set(text)
        if self.status_label.cget("bg") != bg:
            self.status_label.configure(bg=bg, fg=fg)

    def _add_viewport_chat(self, text, color=None, shadow_color=None):
        self.viewport_chat.append((time.time(), text, color or CHAT_COLOR,
                                   shadow_color or "#0a0e14"))

    def _project_face(self, pts, eye, right, up, fwd, scale, cx, cy, near=0.15):
        cam = []
        for p in pts:
            dx, dy, dz = p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]
            cam.append((dx * right[0] + dy * right[1] + dz * right[2],
                        dx * up[0] + dy * up[1] + dz * up[2],
                        dx * fwd[0] + dy * fwd[1] + dz * fwd[2]))
        # clip against z >= near
        clipped = []
        prev = cam[-1]
        prev_in = prev[2] >= near
        for cur in cam:
            cur_in = cur[2] >= near
            if cur_in != prev_in:
                denom = cur[2] - prev[2]
                if abs(denom) > 1e-9:
                    t = (near - prev[2]) / denom
                    clipped.append((prev[0] + (cur[0] - prev[0]) * t,
                                    prev[1] + (cur[1] - prev[1]) * t,
                                    near))
            if cur_in:
                clipped.append(cur)
            prev, prev_in = cur, cur_in
        if len(clipped) < 3:
            return None
        out = []
        for x, y, z in clipped:
            out.append(cx + (x / z) * scale)
            out.append(cy - (y / z) * scale)
        return out

    def _redraw_viewport(self):
        canvas = self.canvas
        canvas.delete("all")
        w = max(1, canvas.winfo_width())
        h = max(1, canvas.winfo_height())
        if w < 64 or h < 64:
            return
        eye_height = 1.62
        if self.flags["sit"]:
            eye_height = 0.72
        elif self.flags["crawl"]:
            eye_height = 0.65
        elif self.flags["sneak"]:
            eye_height = 1.15
        elif self.in_water or self.flags["swim"]:
            eye_height = 0.95
        eye = (self.pos[0], self.pos[1] + eye_height, self.pos[2])
        yaw, pitch = self.yaw, self.pitch
        cp = math.cos(pitch)
        fwd = (-math.sin(yaw) * cp, math.sin(pitch), -math.cos(yaw) * cp)
        right = (math.cos(yaw), 0.0, -math.sin(yaw))
        # up = right x fwd
        up = (right[1] * fwd[2] - right[2] * fwd[1],
              right[2] * fwd[0] - right[0] * fwd[2],
              right[0] * fwd[1] - right[1] * fwd[0])
        fov = math.radians(75.0)
        scale = (h * 0.5) / math.tan(fov * 0.5)
        cx, cy = w * 0.5, h * 0.5
        aspect = w / h
        fov_h = 2.0 * math.atan(math.tan(fov * 0.5) * aspect) + 0.15

        underwater = bool(self.in_water and eye[1] <= SEA_LEVEL + 0.75)
        horizon = min(h, max(0, int(cy + math.tan(pitch) * scale * 0.45)))
        # sky gradient bands
        top_col = (32, 83, 150) if underwater else (64, 110, 175)
        hor_col = (19, 67, 122) if underwater else (168, 204, 232)
        bands = 12
        for i in range(bands):
            t = i / (bands - 1)
            col = tuple(int(top_col[k] + (hor_col[k] - top_col[k]) * t) for k in range(3))
            y0 = int(horizon * i / bands)
            y1 = int(horizon * (i + 1) / bands) + 1
            canvas.create_rectangle(0, y0, w, y1, fill=_color_hex(col), outline="")
        ground_col = (20, 62, 104) if underwater else (92, 117, 132)
        canvas.create_rectangle(0, horizon, w, h, fill=_color_hex(ground_col), outline="")

        # ---- collect terrain faces
        base_x = int(math.floor(eye[0]))
        base_z = int(math.floor(eye[2]))
        radius = 15 if w >= 700 else 11
        hf_x, hf_z = -math.sin(yaw), -math.cos(yaw)
        faces = []
        max_dist2 = radius * radius
        cell_cache = {}

        def cell(x, z):
            key = (x, z)
            if key not in cell_cache:
                cell_cache[key] = self._column(x, z)
            return cell_cache[key]

        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                dist2 = dx * dx + dz * dz
                if dist2 > max_dist2:
                    continue
                wx, wz = base_x + dx, base_z + dz
                vx, vz = wx + 0.5 - eye[0], wz + 0.5 - eye[2]
                dist = math.sqrt(vx * vx + vz * vz)
                if dist > 1.2:
                    dot = vx * hf_x + vz * hf_z
                    if dot < dist * math.cos(fov_h * 0.5) - 0.4:
                        continue
                top, block, water = cell(wx, wz)
                face_y = top + 1.0
                if eye[1] < face_y - 0.25:
                    # camera below this column top: skip the top face
                    pass
                else:
                    top_rgb, side_rgb = block_colors(block)
                    variation = ((wx * 73856093 ^ wz * 19349663) & 7) - 3
                    top_rgb = (top_rgb[0] + variation, top_rgb[1] + variation, top_rgb[2] + variation)
                    pts = ((wx, face_y, wz), (wx + 1, face_y, wz),
                           (wx + 1, face_y, wz + 1), (wx, face_y, wz + 1))
                    cxm, cym, czm = wx + 0.5, face_y, wz + 0.5
                    depth = (cxm - eye[0]) ** 2 + (cym - eye[1]) ** 2 + (czm - eye[2]) ** 2
                    faces.append((depth, pts, _color_hex(top_rgb)))
                # side faces toward the camera where the neighbour is lower
                top_rgb, side_rgb = block_colors(block)
                # north/south (z constant)
                for nz_off, face_z, shade in ((-1, wz, 0.72), (1, wz + 1, 0.84)):
                    if (nz_off < 0 and eye[2] < wz) or (nz_off > 0 and eye[2] > wz + 1):
                        nb = cell(wx, wz + nz_off)
                        nb_y = nb[0] + 1.0
                        if nb_y < face_y - 0.01:
                            pts = ((wx, nb_y, face_z), (wx + 1, nb_y, face_z),
                                   (wx + 1, face_y, face_z), (wx, face_y, face_z))
                            depth = (wx + 0.5 - eye[0]) ** 2 + (face_y - 0.5 - eye[1]) ** 2 + (face_z - eye[2]) ** 2
                            faces.append((depth, pts, _shade(side_rgb, shade)))
                # east/west (x constant)
                for nx_off, face_x, shade in ((-1, wx, 0.58), (1, wx + 1, 0.78)):
                    if (nx_off < 0 and eye[0] < wx) or (nx_off > 0 and eye[0] > wx + 1):
                        nb = cell(wx + nx_off, wz)
                        nb_y = nb[0] + 1.0
                        if nb_y < face_y - 0.01:
                            pts = ((face_x, nb_y, wz), (face_x, nb_y, wz + 1),
                                   (face_x, face_y, wz + 1), (face_x, face_y, wz))
                            depth = (face_x - eye[0]) ** 2 + (face_y - 0.5 - eye[1]) ** 2 + (wz + 0.5 - eye[2]) ** 2
                            faces.append((depth, pts, _shade(side_rgb, shade)))

        faces.sort(key=lambda item: item[0], reverse=True)
        for _depth, pts, color in faces:
            flat = self._project_face(pts, eye, right, up, fwd, scale, cx, cy)
            if flat is None:
                continue
            # quick off-screen rejection
            xs = flat[0::2]
            ys = flat[1::2]
            if max(xs) < 0 or min(xs) > w or max(ys) < 0 or min(ys) > h:
                continue
            canvas.create_polygon(*flat, fill=color, outline=color, width=1)

        # ---- remote players (only live entries in this realm)
        if self.joined:
            now_seen = time.monotonic()
            for pid, entry in list(self.players.items()):
                if self.session and pid == self.session.player_id:
                    continue
                entry_realm = entry.get("realm")
                if (isinstance(entry_realm, dict) and isinstance(self.realm, dict)
                        and entry_realm != self.realm):
                    continue
                pos = entry.get("position")
                if not (isinstance(pos, (list, tuple)) and len(pos) == 3):
                    continue
                last_seen = entry.get("last_seen")
                if isinstance(last_seen, (int, float)) and now_seen - last_seen > 15.0:
                    continue
                try:
                    px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
                except (TypeError, ValueError):
                    continue
                info = entry.get("motion_info") or {}
                # Real 1207 motion has no ride/sit bit: a minecart rider uses
                # ordinary flags, with its pose position glued to the cart.
                dead = bool(info.get("dead"))
                sneaking = bool(info.get("sneaking"))
                swimming = bool(info.get("swimming"))
                body_scale = 1.0
                if dead:
                    body_scale = 0.45
                elif sneaking or swimming:
                    body_scale = 0.78
                dx, dy, dz = px - eye[0], py + 0.9 * body_scale - eye[1], pz - eye[2]
                zc = dx * fwd[0] + dy * fwd[1] + dz * fwd[2]
                if zc <= 0.3 or zc > 45:
                    continue
                xc = dx * right[0] + dy * right[1] + dz * right[2]
                yc = dx * up[0] + dy * up[1] + dz * up[2]
                sx = cx + xc / zc * scale
                sy = cy - yc / zc * scale
                if not (-100 < sx < w + 100 and -100 < sy < h + 100):
                    continue
                height_px = max(12.0, min(h * 0.8, 1.8 * scale / zc)) * body_scale
                width_px = max(7.0, height_px * 0.42)
                body_fill = "#7d8894" if dead else "#39506b"
                leg_fill = "#65707c" if dead else "#2a394b"
                # legs/body/head blocky avatar
                canvas.create_rectangle(sx - width_px / 2, sy - height_px * 0.38,
                                        sx + width_px / 2, sy,
                                        fill=body_fill, outline="#101820")
                canvas.create_rectangle(sx - width_px / 2, sy,
                                        sx + width_px / 2, sy + height_px * 0.45,
                                        fill=leg_fill, outline="#101820")
                canvas.create_oval(sx - width_px * 0.42, sy - height_px * 0.8,
                                   sx + width_px * 0.42, sy - height_px * 0.34,
                                   fill="#d7a37a", outline="#101820")
                if info.get("blocking") or info.get("using_item") or info.get("swinging"):
                    arm_x = sx + width_px * 0.55
                    canvas.create_rectangle(arm_x, sy - height_px * 0.32,
                                            arm_x + width_px * 0.42, sy - height_px * 0.02,
                                            fill="#c79269", outline="#101820")
                look = entry.get("look")
                name = entry.get("name") or pid[:8]
                if look is not None:
                    cols = self._look_accent(int(look))
                    canvas.create_rectangle(sx - width_px / 2, sy - height_px * 0.38,
                                            sx + width_px / 2, sy - height_px * 0.06,
                                            fill=cols, outline="")
                canvas.create_text(sx, sy - height_px * 0.88, text=name, fill="#0c1118",
                                   font=("Segoe UI", 9, "bold"))
                canvas.create_text(sx - 1, sy - height_px * 0.88 - 1, text=name, fill="white",
                                   font=("Segoe UI", 9, "bold"))

        # ---- held item / hand
        hand_x = w - 94
        hand_y = h - 46
        if self.flags["block"]:
            canvas.create_rectangle(hand_x - 30, hand_y - 72, hand_x + 34, hand_y - 4,
                                    fill="#9bb7c9", outline="#26323e", width=2)
            canvas.create_text(hand_x + 2, hand_y - 38, text="BLOCK", fill="#101820",
                               font=("Consolas", 8, "bold"))
        else:
            swing = 0 if self.swing_timer <= 0 else int((self.swing_timer / 0.35) * 26)
            hx = hand_x + swing
            canvas.create_polygon(hx - 22, h - 18, hx + 28, h - 36, hx + 38, h - 10,
                                  hx - 8, h + 6, fill="#c79269", outline="#2a1c14", width=2)
            color = self._item_color(self.held_item)
            canvas.create_rectangle(hx + 18, h - 78, hx + 46, h - 40, fill=color,
                                    outline="#11151b", width=2)

        if underwater:
            canvas.create_rectangle(0, 0, w, h, fill="#2c6aa0", stipple="gray25", outline="")
        elif self.in_water or self.flags["swim"]:
            canvas.create_rectangle(0, 0, w, h, fill="#5ba5e0", stipple="gray12", outline="")

        # ---- HUD
        if self.connected:
            who = self.session.player_name if self.session else "?"
            realm_txt = realm_label(self.realm) if self.realm else "lobby"
            line1 = f"ONLINE  {who}  |  {realm_txt}  rev {self.revision}"
            l1_color = OK_COLOR
        else:
            line1 = "OFFLINE  (connect in the console)"
            l1_color = WARN_COLOR
        self._hud_text(14, 12, line1, l1_color, ("Consolas", 10, "bold"))
        health = None
        mana = None
        if isinstance(self.profile, dict):
            health = self.profile.get("health")
            mana = self.profile.get("mana")
        if health is not None or mana is not None:
            self._hud_text(14, 32, f"HP {health}   MANA {mana}", "#ffd7d7", ("Consolas", 9))
        flags_txt = self._active_flags_text()
        mode_line = (f"x {self.pos[0]:.1f}  y {self.pos[1]:.1f}  z {self.pos[2]:.1f}   "
                     f"yaw {math.degrees(self.yaw) % 360:.0f}°  pitch {math.degrees(self.pitch):.0f}°")
        self._hud_text(14, 52 if health is not None or mana is not None else 32, mode_line,
                       "#dbe8f5", ("Consolas", 9))
        self._hud_text(14, 72 if health is not None or mana is not None else 52,
                       f"action {self.action}  speed {self.speed_mult:g}x  [{flags_txt}]  "
                       f"block {wire_state_name(self.selected_block_state)}", "#b8c7d9",
                       ("Consolas", 8))
        held_txt = f"held: {item_label(self.held_item)} ({self.held_item})"
        self._hud_text(14, h - 24, held_txt, "#e8eef5", ("Consolas", 8))
        self._hud_text(w - 14, 12, "Pebble in-game window", "#e8f1fa",
                       ("Consolas", 9, "bold"), anchor="ne")

        # crosshair
        cx_i, cy_i = int(cx), int(cy)
        canvas.create_line(cx_i - 8, cy_i, cx_i - 2, cy_i, fill="#11151b", width=2)
        canvas.create_line(cx_i + 2, cy_i, cx_i + 8, cy_i, fill="#11151b", width=2)
        canvas.create_line(cx_i, cy_i - 8, cx_i, cy_i - 2, fill="#11151b", width=2)
        canvas.create_line(cx_i, cy_i + 2, cx_i, cy_i + 8, fill="#11151b", width=2)
        canvas.create_line(cx_i - 7, cy_i, cx_i - 2, cy_i, fill="white", width=1)
        canvas.create_line(cx_i + 2, cy_i, cx_i + 7, cy_i, fill="white", width=1)
        canvas.create_line(cx_i, cy_i - 7, cx_i, cy_i - 2, fill="white", width=1)
        canvas.create_line(cx_i, cy_i + 2, cx_i, cy_i + 7, fill="white", width=1)

        # controls hint top/bottom-right
        controls = ("WASD move · drag look · Space jump/up · Ctrl down · Shift sprint\n"
                    "F fly · Z sit · X swim · C sneak · V wave · R respawn")
        self._hud_text(w - 12, h - 44, controls, "#cfe0ef", ("Consolas", 8),
                       anchor="se", shadow=True)

        # recent chat
        now = time.time()
        visible = [(t, text, color, shadow_color)
                   for t, text, color, shadow_color in self.viewport_chat
                   if now - t < 10.0][-6:]
        for i, (ts, text, color, shadow_color) in enumerate(visible):
            y = h - 66 - (len(visible) - 1 - i) * 16
            self._hud_text(14, y, text[:120], color, ("Consolas", 9), shadow=True,
                           shadow_color=shadow_color)

    def _hud_text(self, x, y, text, color, font, anchor="nw", shadow=True,
                  shadow_color="#0a0e14"):
        canvas = self.canvas
        if shadow:
            canvas.create_text(x + 1, y + 1, text=text, fill=shadow_color, font=font,
                               anchor=anchor)
        canvas.create_text(x, y, text=text, fill=color, font=font, anchor=anchor)

    def _look_accent(self, look):
        fields = unpack_look(look)
        shirt_colors = ("#3d7a4b", "#7a2e3f", "#2e3f7a", "#8a6b2e", "#343a42",
                        "#cbbfa8", "#5d3b6f", "#2f6f70")
        return shirt_colors[fields.get("shirt_color", 0) % len(shirt_colors)]

    def _item_color(self, item_id):
        try:
            colors = BLOCKS
            idx = 1 + (int(item_id) % (len(colors) - 1))
            return _color_hex(colors[idx][1])
        except Exception:
            return "#9aa7b5"
