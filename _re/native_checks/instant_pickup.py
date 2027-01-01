"""Check for ``instant_pickup.mine_ground_item`` (builds 2301 and 2801).

``instant_pickup`` is a new native-only mod: it has no assembly stub to be 1:1
with.  The oracle is the documented rule, computed here in Python:

* a message with a tag other than the build's block-break drop tags passes
  through: the displaced ``lea`` is replayed, ``rax`` and the message are
  untouched. 2301 handles ``mine_ground_item`` (``0x94``); 2801 handles both
  ``mine_ground_item`` (``0xB3``) and ``harvest_ground_item`` (``0xB4``), the
  harvest split live 2801 clients use for ordinary block breaks;
* with the run-time switch ``instant_pickup.enabled`` (``PEBBLE_INSTANT_PICKUP_ENABLED``)
  at 0 a ``mine_ground_item`` message passes through the same way;
* a ``mine_ground_item`` message is handed to the game's pickup wrapper with a
  copy of the 32-byte ``ItemStack`` (the wrapper mutates its input stack).  The
  leftover count at ``out+0x16`` decides:
  - leftover 0: the local ground-item entry (``*(client+0x18930) + r14*0x408``,
    bound-checked against ``*(client+0x18938)``) gets the skip flag
    ``+0x3fe = 1``, ``rax = 1`` and the send is skipped (``ACTION_SKIP`` to
    ``0x1401b0817``);
  - leftover >= original count (inventory full): nothing marked, the message is
    sent unchanged (``ACTION_CONTINUE``);
  - 0 < leftover < original count: the leftover is written back at
    ``message+0x76`` and the send proceeds (``ACTION_CONTINUE``).

The native side runs the DLL's own seams (``pebble_test_instant_pickup_*``),
which build a synthetic client/message frame, run the real ``run_hook`` and
report the outcome. On 2801 the live handler additionally retires the
consumed entry and resumes the remaining candidates. The Rust regression
test pickup_2801_retires_only_consumed_entries covers that final step.

``instant_pickup.addresses@2301`` ties the Rust constants (exported by the
DLL), the manifest fields and the bytes in the 2301 executable together.
``instant_pickup.mine_ground_item@2801`` and ``instant_pickup.addresses@2801``
do the same for build 2801 (tag ``0xB3``, message in ``rdi``, channel
``+0x1010``, hook ``0x1402075D2``); both ``0xB3`` and ``0xB4`` (harvest) are
handled, while ``0xB5`` (throw) and ``0xAC`` (drop) pass through.
"""
import ctypes
import struct

from mods.clientside.src import builds, native_mods

HOOK_ID = "instant_pickup.mine_ground_item"
MOD_NAME = "instant_pickup"
MAX_TEST_ENTRIES = 8
FIELD_NAMES = ("action", "rax", "message_count", "marked", "marked_total",
                "hits", "other_tag", "disabled", "full", "partial", "added",
                "marked_entries", "mark_failed", "add_failed", "last_item",
                "last_count", "last_leftover", "last_tag", "last_index")


class PickupOutcome(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in FIELD_NAMES]


# (label, tag, enabled, item_id, count, capacity, index, entries)
CASES = [
    ("break one item", 0x94, 1, 3, 1, 10, 0, 5),
    ("break one item, last entry", 0x94, 1, 3, 1, 10, 4, 5),
    ("stack of 8 fits", 0x94, 1, 7, 8, 10, 2, 5),
    ("inventory full", 0x94, 1, 3, 5, 0, 1, 5),
    ("inventory full, entry 0", 0x94, 1, 9, 64, 0, 0, 1),
    ("partial: 2 of 5", 0x94, 1, 3, 5, 2, 1, 5),
    ("partial: 63 of 64", 0x94, 1, 11, 64, 63, 3, 4),
    ("other tag 0x95", 0x95, 1, 3, 5, 10, 0, 5),
    ("other tag 0x8d", 0x8D, 1, 3, 5, 10, 0, 5),
    ("switch off", 0x94, 0, 3, 5, 10, 0, 5),
    ("full add, index == count", 0x94, 1, 3, 1, 10, 5, 5),
    ("full add, empty vector", 0x94, 1, 3, 1, 10, 0, 0),
    ("full add, index past 8", 0x94, 1, 3, 1, 10, 9, 9),
    ("zero capacity", 0x94, 1, 3, 1, 0, 0, 3),
    ("coin item 300", 0x94, 1, 300, 1, 5, 0, 2),
    ("other tag, switch off", 0x8D, 0, 3, 5, 10, 0, 5),
]

# Build 2801: block-break drops are `mine_ground_item` (0xB3) and
# `harvest_ground_item` (0xB4); both are handled. 0xB5 (throw), 0xAC (drop)
# and the old 2301 0x94 share the send site and pass through.
CASES_2801 = [
    ("break one item", 0xB3, 1, 3, 1, 10, 0, 5),
    ("break one item, last entry", 0xB3, 1, 3, 1, 10, 4, 5),
    ("stack of 8 fits", 0xB3, 1, 7, 8, 10, 2, 5),
    ("inventory full", 0xB3, 1, 3, 5, 0, 1, 5),
    ("inventory full, entry 0", 0xB3, 1, 9, 64, 0, 0, 1),
    ("partial: 2 of 5", 0xB3, 1, 3, 5, 2, 1, 5),
    ("partial: 63 of 64", 0xB3, 1, 11, 64, 63, 3, 4),
    ("harvest tag 0xb4", 0xB4, 1, 3, 1, 10, 2, 5),
    ("harvest full inventory", 0xB4, 1, 3, 5, 0, 0, 4),
    ("harvest partial", 0xB4, 1, 3, 5, 2, 1, 4),
    ("throw tag 0xb5", 0xB5, 1, 3, 5, 10, 0, 5),
    ("drop tag 0xac", 0xAC, 1, 3, 5, 10, 0, 5),
    ("2301 tag 0x94", 0x94, 1, 3, 5, 10, 0, 5),
    ("switch off", 0xB3, 0, 3, 5, 10, 0, 5),
    ("full add, index == count", 0xB3, 1, 3, 1, 10, 5, 5),
    ("full add, empty vector", 0xB3, 1, 3, 1, 10, 0, 0),
    ("full add, index past 8", 0xB3, 1, 3, 1, 10, 9, 9),
    ("zero capacity", 0xB3, 1, 3, 1, 0, 0, 3),
    ("coin item 300", 0xB3, 1, 300, 1, 5, 0, 2),
    ("harvest tag, switch off", 0xB4, 0, 3, 5, 10, 0, 5),
]

SEED_RAX = 0xDEADBEEFCAFE1234


def expected_case(tag, enabled, item_id, count, capacity, index, entries,
                   mine_tag=0x94, harvest_tag=None):
    """The documented rule, in Python."""
    entries = min(entries, MAX_TEST_ENTRIES)
    result = {name: 0 for name in FIELD_NAMES}
    result["action"] = 0
    result["rax"] = SEED_RAX
    result["message_count"] = count & 0xFFFF
    result["hits"] = 1
    result["last_tag"] = tag
    result["last_index"] = index
    if tag != mine_tag and tag != harvest_tag:
        result["other_tag"] = 1
        return result
    if enabled == 0:
        result["disabled"] = 1
        return result
    added = min(count, capacity)
    leftover = count - added
    result["last_item"] = item_id & 0xFFFF
    result["last_count"] = count & 0xFFFF
    result["last_leftover"] = leftover
    if leftover == 0:
        result["added"] = 1
        result["rax"] = 1
        result["action"] = 1
        if index < entries:
            result["marked"] = 1
            result["marked_total"] = 1
            result["marked_entries"] = 1
        else:
            result["mark_failed"] = 1
    elif leftover >= count:
        result["full"] = 1
    else:
        result["partial"] = 1
        result["message_count"] = leftover
    return result


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    run = lib.pebble_test_instant_pickup_run
    run.argtypes = [ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint32,
                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint64,
                     ctypes.c_uint32, ctypes.POINTER(PickupOutcome)]
    run.restype = ctypes.c_uint32
    reset = lib.pebble_test_instant_pickup_reset
    reset.argtypes, reset.restype = [], None

    def runner(tag, enabled, item_id, count, capacity, index, entries):
        reset()
        outcome = PickupOutcome()
        action = run(tag, enabled, item_id, count, capacity, index, entries,
                      ctypes.byref(outcome))
        result = {name: getattr(outcome, name) for name in FIELD_NAMES}
        result["raw_action"] = action
        return result

    return runner


def _expected_action(tag, enabled, item_id, count, capacity, index, entries):
    # The documented action constant: 2 = ACTION_CONTINUE, 3 = ACTION_SKIP.
    expected = expected_case(tag, enabled, item_id, count, capacity, index, entries)
    return {**expected, "raw_action": 3 if expected["action"] else 2}


def _expected_action_2801(tag, enabled, item_id, count, capacity, index, entries):
    expected = expected_case(tag, enabled, item_id, count, capacity, index, entries,
                              mine_tag=0xB3, harvest_tag=0xB4)
    return {**expected, "raw_action": 3 if expected["action"] else 2}


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    run = lib.pebble_test_instant_pickup_run_2801
    run.argtypes = [ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint32,
                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint64,
                     ctypes.c_uint32, ctypes.POINTER(PickupOutcome)]
    run.restype = ctypes.c_uint32
    reset = lib.pebble_test_instant_pickup_reset
    reset.argtypes, reset.restype = [], None

    def runner(tag, enabled, item_id, count, capacity, index, entries):
        reset()
        outcome = PickupOutcome()
        action = run(tag, enabled, item_id, count, capacity, index, entries,
                      ctypes.byref(outcome))
        result = {name: getattr(outcome, name) for name in FIELD_NAMES}
        result["raw_action"] = action
        return result

    return runner


def _expected_addresses():
    hooks = {hook["id"]: hook for hook in
             native_mods.load_manifest(build="2301")["hooks"]}
    assert HOOK_ID in hooks, f"{HOOK_ID} missing from the 2301 manifest"
    hook = hooks[HOOK_ID]
    # Manifest fields, one by one.
    assert hook["mod"] == MOD_NAME
    assert hook["entry"] == "jmp"
    assert hook["original"] == "488d8ed0530000"
    assert hook["hook_va"].lower() == "0x1401b0808"
    assert hook["resume_va"].lower() == "0x1401b080f"
    assert hook["skip_va"].lower() == "0x1401b0817"
    assert hook["original_export"] == "PEBBLE_ORIGINAL_INSTANT_PICKUP_2301"
    assert hook["skip_export"] == "PEBBLE_SKIP_INSTANT_PICKUP_2301"
    assert hook["trampoline_export"] == "PEBBLE_TRAMP_INSTANT_PICKUP_2301"
    assert hook.get("exclude_patches") == []
    assert hook.get("builds") == ["2301"]
    # It joins `--native-mods all`, but is never on by default before the
    # in-game proof.
    assert hook.get("explicit_only") is not True
    assert hook.get("default") is not True
    assert isinstance(hook.get("description"), str) and hook["description"]

    hook_va = int(hook["hook_va"], 16)
    resume_va = int(hook["resume_va"], 16)
    skip_va = int(hook["skip_va"], 16)
    exe = builds.by_id("2301").find_exe()
    assert exe is not None, "the 2301 executable is not installed"
    import pefile

    pe = pefile.PE(str(exe), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase

    def read(va, size):
        with open(exe, "rb") as handle:
            handle.seek(pe.get_offset_from_rva(va - image_base))
            return handle.read(size)

    raw = read(hook_va, 7)
    assert raw.hex() == hook["original"], f"exe has {raw.hex()}, manifest {hook['original']}"
    assert raw == bytes.fromhex("488d8ed0530000")
    assert raw[0] == 0x48 and raw[1] == 0x8D, "must be `lea rcx,[rsi+0x53d0]`"
    assert hook_va + len(raw) == resume_va
    # The resume is `mov rdx, rbx`, then `call 0x14079e380`.
    assert read(resume_va, 3) == bytes.fromhex("4889da")
    queue_call_va = resume_va + 3
    call_bytes = read(queue_call_va, 5)
    queue_target = queue_call_va + 5 + struct.unpack_from("<i", call_bytes, 1)[0]
    assert call_bytes[0] == 0xE8 and queue_target == 0x14079E380
    # The skip target is `test al, al` (then `je 0x1401b0a54`).
    assert read(skip_va, 2) == bytes.fromhex("84c0")
    assert read(skip_va + 2, 6) == bytes.fromhex("0f8435020000")
    return {"hook": hook_va, "resume": resume_va, "skip": skip_va,
            "pickup_fn": 0x1402EE0F0, "queue_target": queue_target,
            "enabled": 1}


def _native_addresses(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def runner():
        assert read("PEBBLE_TRAMP_INSTANT_PICKUP_2301") != 0, (
            "the trampoline export is null")
        return {
            "hook": read("PEBBLE_INSTANT_PICKUP_HOOK_VA_2301"),
            "resume": read("PEBBLE_INSTANT_PICKUP_RESUME_VA_2301"),
            "skip": read("PEBBLE_INSTANT_PICKUP_SKIP_VA_2301"),
            "pickup_fn": read("PEBBLE_INSTANT_PICKUP_PICKUP_FN_VA_2301"),
            "enabled": read("PEBBLE_INSTANT_PICKUP_ENABLED"),
        }

    return runner


def _exe_reader(build):
    exe = builds.by_id(build).find_exe()
    assert exe is not None, f"the {build} executable is not installed"
    import pefile

    pe = pefile.PE(str(exe), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase

    def read(va, size):
        with open(exe, "rb") as handle:
            handle.seek(pe.get_offset_from_rva(va - image_base))
            return handle.read(size)

    return read


def _expected_addresses_2801():
    hooks = {hook["id"]: hook for hook in
             native_mods.load_manifest(build="2801")["hooks"]}
    assert HOOK_ID in hooks, f"{HOOK_ID} missing from the 2801 manifest"
    hook = hooks[HOOK_ID]
    # Manifest fields, one by one.
    assert hook["mod"] == MOD_NAME
    assert hook["entry"] == "jmp"
    assert hook["original"] == "488d8e10100000"
    assert hook["hook_va"].lower() == "0x1402075d2"
    assert hook["resume_va"].lower() == "0x1402075d9"
    assert hook["skip_va"].lower() == "0x140206240"
    assert hook["original_export"] == "PEBBLE_ORIGINAL_INSTANT_PICKUP_2801"
    assert hook["skip_export"] == "PEBBLE_SKIP_INSTANT_PICKUP_2801"
    assert hook["trampoline_export"] == "PEBBLE_TRAMP_INSTANT_PICKUP_2801"
    assert hook.get("exclude_patches") == []
    assert hook.get("builds") == ["2801"]
    assert hook.get("explicit_only") is not True
    assert hook.get("default") is not True
    assert isinstance(hook.get("description"), str) and hook["description"]
    # The message pointer register: 1 = rdi (the 2801 manifest slot).
    slots = hook.get("slots", {})
    assert int(slots.get("PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER", "0"), 16) == 1

    hook_va = int(hook["hook_va"], 16)
    resume_va = int(hook["resume_va"], 16)
    skip_va = int(hook["skip_va"], 16)
    read = _exe_reader("2801")

    raw = read(hook_va, 7)
    assert raw.hex() == hook["original"], f"exe has {raw.hex()}, manifest {hook['original']}"
    assert raw == bytes.fromhex("488d8e10100000")
    assert raw[0] == 0x48 and raw[1] == 0x8D, "must be `lea rcx,[rsi+0x1010]`"
    assert struct.unpack_from("<I", raw, 3)[0] == 0x1010
    assert hook_va + len(raw) == resume_va
    # The resume is `mov rdx, rdi`, then `call 0x141514a50`.
    assert read(resume_va, 3) == bytes.fromhex("4889fa")
    queue_call_va = resume_va + 3
    call_bytes = read(queue_call_va, 5)
    queue_target = queue_call_va + 5 + struct.unpack_from("<i", call_bytes, 1)[0]
    assert call_bytes[0] == 0xE8 and queue_target == 0x141514A50
    # Continue at cmp r12,[rsp+0xa0]; je cleanup; mov r14,[r12].
    assert read(queue_call_va + 5, 8) == bytes.fromhex("84c00f8469030000")
    assert read(skip_va, 18) == bytes.fromhex("4c3ba424a00000000f84041700004d8b3424")
    assert read(0x1402077e5, 8) == bytes.fromhex("48ff8c2498000000")
    for call, target in ((0x14073256a, 0x140774050), (0x141514b48, 0x14141cba0)):
        raw = read(call, 5)
        assert raw[0] == 0xe8 and call + 5 + struct.unpack_from("<i", raw, 1)[0] == target
    return {"hook": hook_va, "resume": resume_va, "skip": skip_va,
            "pickup_fn": 0x14037CAF0, "queue_target": queue_target,
            "enabled": 1, "tag": 0xB3}


def _native_addresses_2801(dll):
    lib = ctypes.WinDLL(str(dll))

    def read(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def runner():
        assert read("PEBBLE_TRAMP_INSTANT_PICKUP_2801") != 0, (
            "the 2801 trampoline export is null")
        return {
            "hook": read("PEBBLE_INSTANT_PICKUP_HOOK_VA_2801"),
            "resume": read("PEBBLE_INSTANT_PICKUP_RESUME_VA_2801"),
            "skip": read("PEBBLE_INSTANT_PICKUP_SKIP_VA_2801"),
            "pickup_fn": read("PEBBLE_INSTANT_PICKUP_PICKUP_FN_VA_2801"),
            "enabled": read("PEBBLE_INSTANT_PICKUP_ENABLED"),
            "tag": read("PEBBLE_INSTANT_PICKUP_TAG_2801"),
        }

    return runner


HOOKS = {
    "instant_pickup.mine_ground_item@2301": {
        "cases": CASES,
        "expected": _expected_action,
        "native": _native,
        "compare": ("action", "raw_action", "rax", "message_count", "marked",
                    "marked_total", "hits", "other_tag", "disabled", "full",
                    "partial", "added", "marked_entries", "mark_failed",
                    "add_failed", "last_item", "last_count", "last_leftover",
                    "last_tag", "last_index"),
    },
    "instant_pickup.addresses@2301": {
        "cases": [("hook site",)],
        "expected": lambda: _expected_addresses(),
        "native": _native_addresses,
        "compare": ("hook", "resume", "skip", "pickup_fn", "enabled"),
    },
    "instant_pickup.mine_ground_item@2801": {
        "cases": CASES_2801,
        "expected": _expected_action_2801,
        "native": _native_2801,
        "compare": ("action", "raw_action", "rax", "message_count", "marked",
                    "marked_total", "hits", "other_tag", "disabled", "full",
                    "partial", "added", "marked_entries", "mark_failed",
                    "add_failed", "last_item", "last_count", "last_leftover",
                    "last_tag", "last_index"),
    },
    "instant_pickup.addresses@2801": {
        "cases": [("hook site",)],
        "expected": _expected_addresses_2801,
        "native": _native_addresses_2801,
        "compare": ("hook", "resume", "skip", "pickup_fn", "enabled", "tag"),
    },
}
