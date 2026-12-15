"""Launch the minimal Pebble GUI client.

    python -m client
    python -m client --server 127.0.0.1:28443 --name qwen --token <64hex>
    python -m client --server tls://pebbleworlds.com:28443 --connect

Left: console.  Right: in-game voxel window.  Type `.help` in the console.
"""
from __future__ import annotations

import argparse
import os
import sys


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", default=None,
                        help="server address (default tls://pebbleworlds.com:28443, "
                             "or PEBBLE_GUI_SERVER)")
    parser.add_argument("--name", default=None,
                        help="account name, or name:password (default qwen, or PEBBLE_GUI_NAME)")
    parser.add_argument("--password", default=None,
                        help="Pebble website password for fresh login (or PEBBLE_GUI_PASSWORD)")
    parser.add_argument("--token", default=None,
                        help="reconnect token (default PEBBLE_RECONNECT or ./reconnect_token)")
    parser.add_argument("--invite", default=None, help="website invite ticket (pb_...)")
    parser.add_argument("--web-url", default=None,
                        help="website login base URL (default PEBBLE_WEB_URL or https://pebbleworlds.com)")
    parser.add_argument("--world-size", type=int, default=None,
                        help="horizontal wrap size for poses/edits (default 384)")
    parser.add_argument("--connect", action="store_true",
                        help="connect immediately on launch")
    parser.add_argument("--no-connect", action="store_true",
                        help="ignored (launch is offline until Connect is clicked)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        import tkinter as tk
    except ImportError as exc:
        print(f"client: Tkinter is unavailable: {exc}", file=sys.stderr)
        return 1

    from .app import PebbleGuiApp
    root = tk.Tk()
    app = PebbleGuiApp(root, args)
    if getattr(args, "invite", None):
        app.invite_var.set(args.invite)
    if getattr(args, "password", None):
        app.password_var.set(args.password)
    if getattr(args, "web_url", None):
        app.web_url = args.web_url
    if getattr(args, "connect", False) and not app.connected and not app.connecting:
        root.after(250, app._connect)
    try:
        root.mainloop()
    finally:
        try:
            if app.net is not None:
                app.net.close(graceful=True)
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

