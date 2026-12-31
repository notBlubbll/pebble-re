"""Differential check for ``profile_save.encode``.

The native seam ``pebble_test_profile_save_encode`` (``pebble_native.dll``)
turns one progress JSON into the ``save_progress`` frames the mod sends: gzip
(stored deflate blocks) -> base64 -> 7500-character pages -> one
length-prefixed JSON frame per page.

The expected side is Python's gzip/base64 of the same JSON, and the answers are
compared *semantically*: the native frames are parsed like the server does, the
pages concatenated in index order and gunzipped, and the result must equal the
input. The gzip encoder may differ (stored blocks vs compressed, so the page
count is not comparable), but the decompressed bytes and the page shape are:
every page but the last is exactly ``PAGE_CHARS`` base64 characters.

Build 2301 and 2801 add the per-build site checks: the 11 hooks of
``manifest/profile_save-<build>.json`` must match the bytes in that build's
executable, and the DLL's exported constants must equal the manifest and the
executable-derived values (``profile_save.capture@<build>``,
``profile_save.send@<build>``, ``profile_save.probe.guard@<build>`` and
``profile_save.addresses@<build>``).
"""
import base64
import ctypes
import gzip
import json
import struct

PAGE_CHARS = 7500
IMAGE_BASE = 0x140000000

# --------------------------------------------------------------------------- #
# build 2301 / 2801 site tables (evidence in docs/builds/<build>/
# native-hooks-profile-save.md)
# --------------------------------------------------------------------------- #

BUILD_TABLES = {
    "2301": {
        "capture": {
            "hook": 0x14024C297,
            "original": "488b9c24200a0000",
            "resume": 0x14024C29F,
            "skip": 0x14024C29F,
            "string": 0xA20,
            "ptr": 0xA28,
            "len": 0xA30,
        },
        "send": {
            "hook": 0x14152AD30,
            "original": "415741564154",
            "resume": 0x14152AD36,
            "skip": 0x14152FC75,
            "pose_tag": 96,
            "save_tag": 66,
            "jump_table": 0x142E4C6A8,
            "pose_arm": 0x14152E37F,
            "save_arm": 0x14152E504,
            "allowed_returns": [
                0x14002FEC3, 0x14003B12B, 0x1414FEB73,
                0x141524C8C, 0x141524E2C, 0x14152504C,
            ],
        },
        "guard": {
            "hook": 0x14024BF64,
            "original": "4883bc2490080000ff",
            "resume": 0x14024BF6D,
            "skip": 0x14024BF6D,
            "option_offset": 0x890,
            "option_in_rdi": 0,
        },
        "probes": {
            "profile_save.probe.checkpoint_worker": 0x140249AF0,
            "profile_save.probe.connection_worker": 0x14150AB60,
            "profile_save.probe.checkpoint": 0x140248130,
            "profile_save.probe.journal": 0x141643010,
            "profile_save.probe.save_worker": 0x140253E20,
            "profile_save.probe.journal_live": 0x1416453F0,
            "profile_save.probe.journal_file_a": 0x14164A030,
            "profile_save.probe.journal_file_b": 0x141646180,
        },
    },
    "2801": {
        "capture": {
            "hook": 0x140327C84,
            "original": "4c8bb424e0080000",
            "resume": 0x140327C8C,
            "skip": 0x140327C8C,
            "string": 0x8E0,
            "ptr": 0x8E8,
            "len": 0x8F0,
        },
        "send": {
            "hook": 0x141ED9980,
            "original": "4157415656575553",
            "resume": 0x141ED9988,
            "skip": 0x141EE2AA6,
            "pose_tag": 122,
            "save_tag": 84,
            "jump_table": 0x14372FC1C,
            "pose_arm": 0x141EDED95,
            "save_arm": 0x141EDA446,
            "allowed_returns": [
                0x140039EF3, 0x140046700, 0x141ECF8BC,
                0x141ECFADC, 0x141F9A388,
            ],
        },
    "guard": {
        "hook": 0x140327BBD,
        "original": "4883ffff7452",
        "resume": 0x140327BC3,
        "skip": 0x140327BC3,
            "option_offset": 0,
            "option_in_rdi": 1,
        },
        "probes": {
            "profile_save.probe.checkpoint_worker": 0x1403256E0,
            "profile_save.probe.connection_worker": 0x141EB1610,
            "profile_save.probe.checkpoint": 0x1403228C0,
            "profile_save.probe.journal": 0x1420107C0,
            "profile_save.probe.save_worker": 0x140330AF0,
            "profile_save.probe.journal_live": 0x142012EC0,
            "profile_save.probe.journal_file_a": 0x142015B70,
            "profile_save.probe.journal_file_b": 0x142013BB0,
        },
    },
}

PROBE_MANIFEST_IDS = [
    "profile_save.probe.checkpoint_worker",
    "profile_save.probe.connection_worker",
    "profile_save.probe.checkpoint",
    "profile_save.probe.journal",
    "profile_save.probe.save_worker",
    "profile_save.probe.journal_live",
    "profile_save.probe.journal_file_a",
    "profile_save.probe.journal_file_b",
]

#: Probes parked on a build: their handlers and trampolines are still in the
#: DLL, but the build's manifest leaves them out after a live run crashed with
#: them (2801, 2026-12-31: both halves of the save/journal group crashed twice
#: in the client while the three call-path probes and the two jump hooks
#: passed - `docs/builds/2801/verification.md`).
PARKED_PROBES = {
    "2801": (
        "profile_save.probe.save_worker",
        "profile_save.probe.journal",
        "profile_save.probe.journal_live",
        "profile_save.probe.journal_file_a",
        "profile_save.probe.journal_file_b",
    ),
}


def _pe_data(build, va, length):
    from mods.clientside.src import builds
    import pefile
    exe = builds.by_id(build).find_exe()
    assert exe is not None, f"build {build} is not installed"
    pe = pefile.PE(data=exe.read_bytes(), fast_load=True)
    return pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, length)


def _manifest_hook(build, hook_id):
    from mods.clientside.src import native_mods
    hooks = [hook for hook in native_mods.load_manifest(build=build)["hooks"]
             if hook["id"] == hook_id]
    assert len(hooks) == 1, f"{hook_id} on {build}: {len(hooks)} entries"
    return hooks[0]


def _int(value):
    return int(value, 16) if isinstance(value, str) else int(value)


def _expected_capture(build):
    table = BUILD_TABLES[build]["capture"]
    hook = _manifest_hook(build, "profile_save.capture")

    def run():
        raw = bytes.fromhex(table["original"])
        assert _int(hook["hook_va"]) == table["hook"]
        assert _int(hook["resume_va"]) == table["resume"]
        assert _int(hook["skip_va"]) == table["skip"]
        assert hook["original"] == table["original"]
        assert hook["builds"] == [build], hook["builds"]
        assert hook["original_export"] == (
            f"PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_{build}")
        assert hook["skip_export"] == (
            f"PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_{build}")
        assert hook["trampoline_export"] == (
            f"PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_{build}")
        assert _pe_data(build, table["hook"], len(raw)) == raw, (
            f"{build} capture bytes at {table['hook']:#x} do not match the manifest")
        assert table["ptr"] == table["string"] + 8
        assert table["len"] == table["ptr"] + 8
        return {
            "hook": table["hook"],
            "resume": table["resume"],
            "string": table["string"],
            "ptr": table["ptr"],
            "len": table["len"],
        }
    return run


def _expected_send(build):
    table = BUILD_TABLES[build]["send"]
    hook = _manifest_hook(build, "profile_save.send")

    def run():
        raw = bytes.fromhex(table["original"])
        assert _int(hook["hook_va"]) == table["hook"]
        assert _int(hook["resume_va"]) == table["resume"]
        assert _int(hook["skip_va"]) == table["skip"]
        assert hook["original"] == table["original"]
        assert hook["builds"] == [build], hook["builds"]
        assert hook["original_export"] == f"PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_{build}"
        assert hook["skip_export"] == f"PEBBLE_SKIP_PROFILE_SAVE_SEND_{build}"
        assert hook["trampoline_export"] == f"PEBBLE_TRAMP_PROFILE_SAVE_SEND_{build}"
        assert _pe_data(build, table["hook"], len(raw)) == raw, (
            f"{build} send bytes at {table['hook']:#x} do not match the manifest")
        # Every allow-listed return address is a call to the serializer.
        for ret in table["allowed_returns"]:
            call = _pe_data(build, ret - 5, 5)
            assert call[0] == 0xE8, f"{ret - 5:#x} is not a call: {call.hex()}"
            target = ret - 5 + 5 + struct.unpack("<i", call[1:5])[0]
            assert target == table["hook"], f"{ret - 5:#x} calls {target:#x}"
        # The dispatch jump table maps each tag (arm = tag - 3) to its arm.
        table_base = table["jump_table"]
        for tag, arm in ((table["pose_tag"], table["pose_arm"]),
                          (table["save_tag"], table["save_arm"])):
            index = tag - 3
            offset = struct.unpack(
                "<i", _pe_data(build, table_base + 4 * index, 4))[0]
            assert table_base + offset == arm, (
                f"{build} tag {tag}: arm {table_base + offset:#x}, expected {arm:#x}")
        # The skip target is the bare `ret` of the serializer epilogue.
        assert _pe_data(build, table["skip"], 1) == b"\xc3", (
            f"{build} skip target {table['skip']:#x} is not a ret")
        return {
            "hook": table["hook"],
            "resume": table["resume"],
            "skip": table["skip"],
            "pose_tag": table["pose_tag"],
            "save_tag": table["save_tag"],
            "allowed_returns": table["allowed_returns"],
        }
    return run


def _expected_guard(build):
    table = BUILD_TABLES[build]["guard"]
    hook = _manifest_hook(build, "profile_save.probe.guard")

    def run():
        raw = bytes.fromhex(table["original"])
        assert _int(hook["hook_va"]) == table["hook"]
        assert _int(hook["resume_va"]) == table["resume"]
        assert _int(hook["skip_va"]) == table["skip"]
        assert hook["original"] == table["original"]
        assert hook["builds"] == [build], hook["builds"]
        assert hook["original_export"] == (
            f"PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_{build}")
        assert hook["skip_export"] == (
            f"PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_{build}")
        assert hook["trampoline_export"] == (
            f"PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_{build}")
        assert _pe_data(build, table["hook"], len(raw)) == raw, (
            f"{build} guard bytes at {table['hook']:#x} do not match the manifest")
        return {
            "hook": table["hook"],
            "resume": table["resume"],
            "option_offset": table["option_offset"],
            "option_in_rdi": table["option_in_rdi"],
        }
    return run


def _read64(lib, name):
    return ctypes.cast(getattr(lib, name),
                        ctypes.POINTER(ctypes.c_uint64))[0]


def _tramp_nonzero(lib, name):
    value = _read64(lib, name)
    assert value != 0, f"{name} is null"
    return True


def _native_capture(build):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))

        def run():
            assert _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_{build}")
            return {
                "hook": _read64(lib, f"PEBBLE_PROFILE_SAVE_CAPTURE_{build}"),
                "resume": _read64(lib, f"PEBBLE_PROFILE_SAVE_CAPTURE_RESUME_{build}"),
                "string": _read64(lib, f"PEBBLE_PROFILE_SAVE_PROGRESS_STRING_OFFSET_{build}"),
                "ptr": _read64(lib, f"PEBBLE_PROFILE_SAVE_PROGRESS_PTR_OFFSET_{build}"),
                "len": _read64(lib, f"PEBBLE_PROFILE_SAVE_PROGRESS_LEN_OFFSET_{build}"),
            }
        return run
    return make


def _native_send(build):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))

        def run():
            assert _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_SEND_{build}")
            count = _read64(lib, f"PEBBLE_PROFILE_SAVE_ALLOWED_RETURN_COUNT_{build}")
            table = ctypes.cast(
                getattr(lib, f"PEBBLE_PROFILE_SAVE_ALLOWED_RETURNS_{build}"),
                ctypes.POINTER(ctypes.c_uint64))
            return {
                "hook": _read64(lib, f"PEBBLE_PROFILE_SAVE_SEND_{build}"),
                "resume": _read64(lib, f"PEBBLE_PROFILE_SAVE_SEND_RESUME_{build}"),
                "skip": _read64(lib, f"PEBBLE_PROFILE_SAVE_SEND_SKIP_{build}"),
                "pose_tag": _read64(lib, f"PEBBLE_PROFILE_SAVE_POSE_MOTION_TAG_{build}"),
                "save_tag": _read64(lib, f"PEBBLE_PROFILE_SAVE_SAVE_PROGRESS_TAG_{build}"),
                "allowed_returns": [table[i] for i in range(count)],
            }
        return run
    return make


def _native_guard(build):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))

        def run():
            assert _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_{build}")
            return {
                "hook": _read64(lib, f"PEBBLE_PROFILE_SAVE_GUARD_{build}"),
                "resume": _read64(lib, f"PEBBLE_PROFILE_SAVE_GUARD_RESUME_{build}"),
                "option_offset": _read64(
                    lib, f"PEBBLE_PROFILE_SAVE_GUARD_OPTION_OFFSET_{build}"),
                "option_in_rdi": _read64(
                    lib, f"PEBBLE_PROFILE_SAVE_GUARD_OPTION_IN_RDI_{build}"),
            }
        return run
    return make


def _active_probe_ids(build):
    """The probe ids a build's manifest carries (not parked on it)."""
    return [hook_id for hook_id in PROBE_MANIFEST_IDS
            if hook_id not in PARKED_PROBES.get(build, ())]


def _expected_addresses(build):
    table = BUILD_TABLES[build]

    def run():
        from mods.clientside.src import native_mods
        hooks = {hook["id"]: hook for hook in
                 native_mods.load_manifest(build=build)["hooks"]
                 if hook["id"].startswith("profile_save.")}
        expected_ids = (["profile_save.capture", "profile_save.send",
                          "profile_save.probe.guard"] + _active_probe_ids(build))
        assert sorted(hooks) == sorted(expected_ids), (build, sorted(hooks))
        for hook_id, hook in hooks.items():
            assert hook["builds"] == [build], (build, hook_id, hook["builds"])
            raw = bytes.fromhex(hook["original"])
            assert _pe_data(build, _int(hook["hook_va"]), len(raw)) == raw, (
                build, hook_id)
        active = _active_probe_ids(build)
        probe_vmas = [table["probes"][hook_id] for hook_id in active]
        for hook_id, va in zip(active, probe_vmas):
            assert _int(hooks[hook_id]["hook_va"]) == va, (build, hook_id)
        hook_vas = ([table["capture"]["hook"], table["send"]["hook"],
                      table["guard"]["hook"]] + probe_vmas)
        return {
            "hook_vas": hook_vas,
            "trampoline_count": len(expected_ids),
        }
    return run


def _native_addresses(build):
    table = BUILD_TABLES[build]
    active = set(_active_probe_ids(build))

    def make(dll):
        lib = ctypes.WinDLL(str(dll))

        def run():
            probe_names = [
                "PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER",
                "PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER",
                "PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT",
                "PEBBLE_PROFILE_SAVE_PROBE_JOURNAL",
                "PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER",
                "PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_LIVE",
                "PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_A",
                "PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_B",
            ]
            # Only the probes the build's manifest carries are compared (the
            # parked ones still exist in the DLL).
            probe_names = [name for hook_id, name in zip(PROBE_MANIFEST_IDS, probe_names)
                           if hook_id in active]
            hook_vas = [
                _read64(lib, f"PEBBLE_PROFILE_SAVE_CAPTURE_{build}"),
                _read64(lib, f"PEBBLE_PROFILE_SAVE_SEND_{build}"),
                _read64(lib, f"PEBBLE_PROFILE_SAVE_GUARD_{build}"),
            ] + [_read64(lib, f"{name}_{build}") for name in probe_names]
            tramps = [
                _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_{build}"),
                _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_SEND_{build}"),
                _tramp_nonzero(lib, f"PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_{build}"),
            ] + [_tramp_nonzero(lib, "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_" + name.split("PROBE_", 1)[1])
                 for name in probe_names]
            return {
                "hook_vas": hook_vas,
                "trampoline_count": len(tramps),
            }
        return run
    return make


def _parse(frames: bytes):
    pages = {}
    lengths = []
    total = None
    pos = 0
    while pos < len(frames):
        size = int.from_bytes(frames[pos:pos + 4], "big")
        body = frames[pos + 4:pos + 4 + size]
        pos += 4 + size
        message = json.loads(body)
        assert message["type"] == "save_progress"
        index = message["index"]
        total = message["total"]
        assert index not in pages, "page sent twice"
        lengths.append(len(message["data"]))
        pages[index] = base64.b64decode(message["data"], validate=True)
    assert total is not None and len(pages) == total, "incomplete page set"
    blob = b"".join(pages[index] for index in range(total))
    return {
        "json": gzip.decompress(blob).decode("utf-8"),
        "page_shape": all(n == PAGE_CHARS for n in lengths[:-1])
                      and 0 < lengths[-1] <= PAGE_CHARS,
    }


def _expected(payload: bytes):
    # Reassemble the same way to prove the format the server will see.
    encoded = base64.b64encode(gzip.compress(payload, mtime=0))
    pages = [encoded[i:i + PAGE_CHARS] for i in range(0, len(encoded), PAGE_CHARS)]
    blob = b"".join(base64.b64decode(page) for page in pages)
    return {
        "json": gzip.decompress(blob).decode("utf-8"),
        "page_shape": all(len(page) == PAGE_CHARS for page in pages[:-1])
                      and 0 < len(pages[-1]) <= PAGE_CHARS,
    }


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_profile_save_encode
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                      ctypes.c_void_p, ctypes.c_size_t]
    entry.restype = ctypes.c_size_t
    out_cap = 8 * 1024 * 1024

    def run(payload: bytes):
        src = ctypes.create_string_buffer(payload, len(payload))
        out = ctypes.create_string_buffer(out_cap)
        written = entry(ctypes.cast(src, ctypes.c_void_p), len(payload),
                        ctypes.cast(out, ctypes.c_void_p), out_cap)
        assert written != 0, "native encoder rejected the payload"
        return _parse(out.raw[:written])

    return run


CASES = [
    ("tiny", b'{"a":1}'),
    ("unicode", b'{"name":"Bl\xc3\xbcb\xc3\xbcl","x":[1,2,3]}'),
    ("one-page-edge", json.dumps({"k": "v" * 5000}, separators=(",", ":")).encode()),
    ("many-pages", json.dumps({"book": {"list": list(range(4000))}},
                              separators=(",", ":")).encode()),
    ("inventory", json.dumps({"inventory": {"list": [{"id": i % 300,
                                                      "n": 3} for i in range(2500)]}},
                             separators=(",", ":")).encode()),
]

HOOKS = {
    "profile_save.encode": {
        "cases": CASES,
        "native": _native,
        "expected": _expected,
        "compare": ["json", "page_shape"],
    },
    "profile_save.encode@2301": {
        "cases": CASES,
        "native": _native,
        "expected": _expected,
        "compare": ["json", "page_shape"],
    },
    "profile_save.encode@2801": {
        "cases": CASES,
        "native": _native,
        "expected": _expected,
        "compare": ["json", "page_shape"],
    },
}

for _build in ("2301", "2801"):
    HOOKS[f"profile_save.capture@{_build}"] = {
        "cases": [(f"capture site {_build}",)],
        "expected": _expected_capture(_build),
        "native": _native_capture(_build),
        "compare": ["hook", "resume", "string", "ptr", "len"],
    }
    HOOKS[f"profile_save.send@{_build}"] = {
        "cases": [(f"send site {_build}",)],
        "expected": _expected_send(_build),
        "native": _native_send(_build),
        "compare": ["hook", "resume", "skip", "pose_tag", "save_tag",
                     "allowed_returns"],
    }
    HOOKS[f"profile_save.probe.guard@{_build}"] = {
        "cases": [(f"guard site {_build}",)],
        "expected": _expected_guard(_build),
        "native": _native_guard(_build),
        "compare": ["hook", "resume", "option_offset", "option_in_rdi"],
    }
    HOOKS[f"profile_save.addresses@{_build}"] = {
        "cases": [(f"all profile_save sites {_build}",)],
        "expected": _expected_addresses(_build),
        "native": _native_addresses(_build),
        "compare": ["hook_vas", "trampoline_count"],
    }
