"""Local editable Hall template format and cell helpers.

The official 2026121207 client renders a hardcoded Hall base template and then
applies the server's `block_snapshot_cells` / `blocks_changed` edit overlay.
This module stores a local override template that the proxy can send in place
of the official Hall snapshot and update from the client's `edit_blocks`
frames.

Template file format (`pebble-hub-template/1`) is JSON:

    {
      "format": "pebble-hub-template/1",
      "name": "hub-template",
      "enabled": true,
      "revision": 1,
      "hide_props": true,
      "bounds": [minx, miny, minz, maxx, maxy, maxz],
      "cells": [[x, y, z, state], ...],
      "source": {...},
      "spawn": [x, y, z]
    }

A cell with an extended value is stored as `[x, y, z, state, extra]`.
Cells with state 0 are meaningful: they override base Hall blocks with air.
"""
from __future__ import annotations

import base64
import json
import os
import struct
from pathlib import Path

FORMAT = "pebble-hub-template/1"
ORDINARY_CELL_SIZE = 7
EXTENDED_CELL_FLAG = 0x80
EXTENDED_CELL_EXTRA_SIZE = 2
MAX_PAGE_CELLS = 1024


class TemplateError(ValueError):
    """Invalid template file or cell data."""


def _validate_cell(x, y, z, state, extra=None):
    if type(x) is not int or type(y) is not int or type(z) is not int:
        raise TemplateError("cell coordinates must be integers")
    if type(state) is not int or not 0 <= state <= 0xFFFF:
        raise TemplateError(f"cell state out of range: {state!r}")
    if not 0 <= x <= 0xFFFF or not 0 <= z <= 0xFFFF:
        raise TemplateError(f"cell x/z out of range: {(x, z)!r}")
    if not 0 <= y <= 0x7F:
        raise TemplateError(f"cell y out of range 0..127: {y!r}")
    if extra is not None:
        if type(extra) is not int or not 0 <= extra <= 0xFFFF:
            raise TemplateError(f"cell extra out of range: {extra!r}")
    return int(x), int(y), int(z), int(state), (None if extra is None else int(extra))


def encode_cells(cells):
    """Encode (x, y, z, state[, extra]) cells in the wire snapshot format."""
    out = bytearray()
    for cell in cells:
        if len(cell) == 4:
            x, y, z, state = cell
            extra = None
        elif len(cell) == 5:
            x, y, z, state, extra = cell
        else:
            raise TemplateError("cell must have 4 or 5 values")
        x, y, z, state, extra = _validate_cell(x, y, z, state, extra)
        if extra is None:
            out += struct.pack("<HHBH", x, z, y, state)
        else:
            out += struct.pack("<HHBH", x, z, y | EXTENDED_CELL_FLAG, state)
            out += struct.pack("<H", extra)
    return bytes(out)


def decode_cells(raw):
    """Decode wire snapshot bytes into (x, y, z, state, extra|None) tuples."""
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise TemplateError("cells payload must be bytes")
    raw = bytes(raw)
    out = []
    offset = 0
    while offset < len(raw):
        if offset + ORDINARY_CELL_SIZE > len(raw):
            raise TemplateError(f"truncated cell at offset {offset}")
        x, z, y_raw, state = struct.unpack_from("<HHBH", raw, offset)
        offset += ORDINARY_CELL_SIZE
        extra = None
        y = y_raw
        if y_raw & EXTENDED_CELL_FLAG:
            y = y_raw & ~EXTENDED_CELL_FLAG
            if offset + EXTENDED_CELL_EXTRA_SIZE > len(raw):
                raise TemplateError(f"truncated extended cell at offset {offset}")
            extra = struct.unpack_from("<H", raw, offset)[0]
            offset += EXTENDED_CELL_EXTRA_SIZE
        out.append(_validate_cell(x, y, z, state, extra))
    return out


def decode_cells_base64(payload):
    if not isinstance(payload, str):
        raise TemplateError("cells payload must be base64 text")
    try:
        raw = base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise TemplateError(f"invalid base64 cells payload: {exc}") from exc
    return decode_cells(raw)


class HubTemplate:
    """Mutable local hub override template."""

    def __init__(self, cells=None, *, name="hub-template", enabled=True,
                 revision=1, hide_props=True, source=None, spawn=None):
        self.cells = {}
        self.extras = {}
        if cells is not None:
            for cell in cells:
                self._put(cell)
        self.name = str(name) if name else "hub-template"
        self.enabled = bool(enabled)
        self.revision = max(0, int(revision))
        self.hide_props = bool(hide_props)
        self.source = dict(source) if isinstance(source, dict) else {}
        self.spawn = list(spawn) if isinstance(spawn, (list, tuple)) and len(spawn) == 3 else None

    def _put(self, cell):
        if isinstance(cell, dict):
            pos = cell.get("position")
            if not isinstance(pos, (list, tuple)) or len(pos) != 3:
                raise TemplateError("cell dict needs a [x, y, z] position")
            x, y, z = pos
            state = cell.get("state", 0)
            extra = cell.get("extra")
        elif isinstance(cell, (list, tuple)):
            if len(cell) == 4:
                x, y, z, state = cell
                extra = None
            elif len(cell) == 5:
                x, y, z, state, extra = cell
            else:
                raise TemplateError("cell list must have 4 or 5 values")
        else:
            raise TemplateError("cell must be a list or dict")
        x, y, z, state, extra = _validate_cell(x, y, z, state, extra)
        key = (x, y, z)
        self.cells[key] = state
        if extra is None:
            self.extras.pop(key, None)
        else:
            self.extras[key] = extra
        return key

    @classmethod
    def from_snapshot_bytes(cls, raw, *, name="hub-template", enabled=True,
                            revision=1, hide_props=True, source=None, spawn=None):
        cells = decode_cells(raw)
        return cls(cells, name=name, enabled=enabled, revision=revision,
                   hide_props=hide_props, source=source, spawn=spawn)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise TemplateError("template JSON must be an object")
        fmt = data.get("format")
        if fmt is not None and fmt != FORMAT:
            raise TemplateError(f"unsupported template format: {fmt!r}")
        raw_cells = data.get("cells", [])
        cells = []
        if isinstance(raw_cells, str):
            cells = decode_cells_base64(raw_cells)
        elif isinstance(raw_cells, dict):
            for key, value in raw_cells.items():
                try:
                    x, y, z = (int(part) for part in str(key).split(","))
                except (TypeError, ValueError):
                    raise TemplateError(f"invalid cell key: {key!r}") from None
                if isinstance(value, dict):
                    cells.append((x, y, z, value.get("state", 0), value.get("extra")))
                elif isinstance(value, (list, tuple)) and len(value) == 2:
                    cells.append((x, y, z, value[0], value[1]))
                else:
                    cells.append((x, y, z, value))
        elif isinstance(raw_cells, list):
            cells = raw_cells
        else:
            raise TemplateError("cells must be a list, dict or base64 string")
        return cls(
            cells,
            name=data.get("name", "hub-template"),
            enabled=data.get("enabled", True),
            revision=data.get("revision", 1),
            hide_props=data.get("hide_props", True),
            source=data.get("source"),
            spawn=data.get("spawn"),
        )

    @classmethod
    def load(cls, path):
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise TemplateError(f"template file not found: {path}") from None
        except (OSError, ValueError) as exc:
            raise TemplateError(f"could not read template {path}: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def load_if_exists(cls, path):
        try:
            return cls.load(path)
        except TemplateError as exc:
            if "not found" in str(exc):
                return None
            raise

    def to_dict(self):
        cells = []
        for key in sorted(self.cells):
            x, y, z = key
            state = self.cells[key]
            extra = self.extras.get(key)
            if extra is None:
                cells.append([x, y, z, state])
            else:
                cells.append([x, y, z, state, extra])
        data = {
            "format": FORMAT,
            "name": self.name,
            "enabled": self.enabled,
            "revision": self.revision,
            "hide_props": self.hide_props,
            "cells": cells,
        }
        bounds = self.bounds()
        if bounds is not None:
            data["bounds"] = bounds
        if self.source:
            data["source"] = self.source
        if self.spawn is not None:
            data["spawn"] = list(self.spawn)
        return data

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), separators=(",", ":")) + "\n",
                       encoding="utf-8")
        os.replace(tmp, path)

    def bounds(self):
        if not self.cells:
            return None
        xs = [key[0] for key in self.cells]
        ys = [key[1] for key in self.cells]
        zs = [key[2] for key in self.cells]
        return [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)]

    def cell_tuples(self):
        out = []
        for key in sorted(self.cells):
            x, y, z = key
            extra = self.extras.get(key)
            if extra is None:
                out.append((x, y, z, self.cells[key]))
            else:
                out.append((x, y, z, self.cells[key], extra))
        return out

    def edit_list(self):
        return [{"position": [x, y, z], "state": state}
                for (x, y, z), state in sorted(self.cells.items())]

    def apply_edits(self, edits):
        """Apply client edit dicts, bump revision, return normalized edits."""
        if not isinstance(edits, list):
            raise TemplateError("edits must be a list")
        normalized = []
        for edit in edits:
            if not isinstance(edit, dict):
                raise TemplateError("edit must be an object")
            pos = edit.get("position")
            if not isinstance(pos, (list, tuple)) or len(pos) != 3:
                raise TemplateError("edit position must be [x, y, z]")
            x, y, z, state, _ = _validate_cell(pos[0], pos[1], pos[2], edit.get("state"))
            key = (x, y, z)
            self.cells[key] = state
            self.extras.pop(key, None)
            normalized.append({"position": [x, y, z], "state": state})
        self.revision += 1
        return normalized

    def snapshot_pages(self, realm, revision=None, max_cells=MAX_PAGE_CELLS):
        """Build `block_snapshot_cells` packets in wire-compatible pages."""
        if not isinstance(realm, dict):
            raise TemplateError("realm must be an object")
        if not 1 <= int(max_cells) <= 2048:
            raise TemplateError("max_cells must be 1..2048")
        cells = self.cell_tuples()
        revision = self.revision if revision is None else int(revision)
        if not cells:
            chunks = [[]]
        else:
            chunks = [cells[i:i + int(max_cells)]
                      for i in range(0, len(cells), int(max_cells))]
        pages = []
        for index, chunk in enumerate(chunks):
            pages.append({
                "type": "block_snapshot_cells",
                "realm": dict(realm),
                "revision": revision,
                "cells": base64.b64encode(encode_cells(chunk)).decode("ascii"),
                "complete": index == len(chunks) - 1,
            })
        return pages
