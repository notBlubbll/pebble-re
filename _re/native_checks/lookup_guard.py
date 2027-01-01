"""Check for ``lookup_guard.null_identity@2801`` and ``lookup_guard.addresses@2801`` (build 2801 only).

``lookup_guard`` is a new native mod: it has no assembly stub to be 1:1 with.
The oracle is the rule the handler plays by, written down in
``mods/native/pebble_native/src/mods/lookup_guard.rs``:

* the table-lookup routine ``0x1407FEAA0`` takes ``rcx`` = a 24-byte result
  struct and ``rdx`` = a table struct: ``[rdx]`` table begin, ``[rdx+8]`` table
  end, ``[rdx+0x10]`` the key object.  It faults with 0xc0000005 at
  ``0x1407FEAFF`` (``cmp rcx, [rax]``) when ``[[rdx+0x10]]`` (the key object's
  first qword, the identity) is null; the crash dump has ``[rdx+0x10]``
  non-null and ``[[rdx+0x10]]`` 0;
* the hook is that identity check, at the routine's entry: with a null table, a
  null key object pointer or a null key word it does not run the original; it
  writes the routine's own not-found result (``[rcx] = 0, [rcx+8] = 4,
  [rcx+0x10] = 0``, the three qword stores at ``0x1407FEC97..0x1407FECAE``),
  sets ``rax = rcx`` (what the stock early return leaves there: ``mov rax,
  rsi``) and returns ``ACTION_RETURN``.  Anything else, and an empty table
  (``[rdx] == [rdx+8]``, where the stock routine returns not-found before it
  reads the key object), returns ``ACTION_CALL_ORIGINAL`` with every register
  untouched.

The native side runs the DLL's own seam (``pebble_test_lookup_guard``) on
synthetic result/table/key buffers: the action, the ``rax`` it left, the result
words and the deltas of the two counters.

``lookup_guard.addresses@2801`` ties the places together: the Rust constants
(exported by the DLL), the manifest, and the bytes in the 2801 executable - the
displaced prologue and its resume, the key-object load, the key-word load, the
faulting compare, and the four not-found instructions.
"""
import ctypes
import struct

from mods.clientside.src import builds, native_mods

HOOK_ID = "lookup_guard.null_identity"
ACTION_RETURN, ACTION_CALL_ORIGINAL = 0, 1
HOOK_VA = 0x1407FEAA0
ORIGINAL = bytes.fromhex("4157415641554154")  # push r15; push r14; push r13; push r12
RESUME_VA = 0x1407FEAA8
KEY_READ_VA = 0x1407FEAC8    # mov r13, [rdx+0x10]  (4c 8b 6a 10)
KEY_WORD_VA = 0x1407FEAF6    # mov rax, [r13]       (49 8b 45 00)
FAULT_VA = 0x1407FEAFF       # cmp rcx, [rax]       (48 3b 08)
NOT_FOUND_VA = 0x1407FEC97
NOT_FOUND = (0, 4, 0)
KEY_OFFSET = 0x10
SEED_RAX = 0xDEADBEEFCAFE1234
RESULT_SIZE = 0x18
KEY_SIZE = 0x20
TABLE_SIZE = 0x20
TABLE_BEGIN = 0x140000000
TABLE_END = 0x140000038
VALID_KEY_WORD = 0x1122334455667788
ABORT_KINDS = ("null", "null_key", "null_word", "empty_null_key")

# (label, kind, initial result words).  kind: "null" (table pointer null),
# "null_key" (key object pointer null), "null_word" (key first qword 0),
# "valid" (non-empty table, non-null key word), "empty" (begin == end, key
# object non-null but zeroed: reading its word would abort), "empty_null_key"
# (begin == end, key object pointer null).
CASES = [
    ("null table", "null", (0, 0, 0)),
    ("null key pointer", "null_key", (0, 0, 0)),
    ("null key word", "null_word", (0, 0, 0)),
    ("valid key", "valid", (0, 0, 0)),
    ("empty table, valid key", "empty", (0, 0, 0)),
    ("empty table, null key pointer", "empty_null_key", (0, 0, 0)),
    ("null table, dirty result", "null", (0x1111, 0x2222, 0x3333)),
    ("null key pointer, dirty result", "null_key", (0x1111, 0x2222, 0x3333)),
    ("null key word, dirty result", "null_word", (0x1111, 0x2222, 0x3333)),
]


def _expected(kind, initial):
    abort = kind in ABORT_KINDS
    return {
        "action": ACTION_RETURN if abort else ACTION_CALL_ORIGINAL,
        "rax": "rcx" if abort else "seed",
        "result": NOT_FOUND if abort else tuple(initial),
        "null_delta": 1 if abort else 0,
        "passed_delta": 0 if abort else 1,
    }


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    seam = lib.pebble_test_lookup_guard
    seam.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64)]
    seam.restype = ctypes.c_uint32
    null_counter = ctypes.c_uint64.in_dll(lib, "PEBBLE_LOOKUP_GUARD_DBG_NULL")
    passed_counter = ctypes.c_uint64.in_dll(lib, "PEBBLE_LOOKUP_GUARD_DBG_PASSED")

    def run(kind, initial):
        result = ctypes.create_string_buffer(RESULT_SIZE)
        struct.pack_into("<3Q", result, 0, *initial)
        key = ctypes.create_string_buffer(KEY_SIZE)
        if kind != "null_word":
            struct.pack_into("<Q", key, 0, VALID_KEY_WORD)
        table = ctypes.create_string_buffer(TABLE_SIZE)
        begin, end = (0, 0) if kind.startswith("empty") else (TABLE_BEGIN, TABLE_END)
        struct.pack_into("<QQ", table, 0, begin, end)
        if kind not in ("null", "null_key", "empty_null_key"):
            struct.pack_into("<Q", table, KEY_OFFSET, ctypes.addressof(key))
        table_ptr = None if kind == "null" else ctypes.cast(table, ctypes.c_void_p)
        null_before = null_counter.value
        passed_before = passed_counter.value
        out_rax = ctypes.c_uint64(0)
        action = seam(ctypes.cast(result, ctypes.c_void_p), table_ptr,
                      ctypes.byref(out_rax))
        words = struct.unpack_from("<3Q", result, 0)
        if out_rax.value == ctypes.addressof(result):
            rax = "rcx"
        elif out_rax.value == SEED_RAX:
            rax = "seed"
        else:
            rax = hex(out_rax.value)
        return {
            "action": action,
            "rax": rax,
            "result": words,
            "null_delta": null_counter.value - null_before,
            "passed_delta": passed_counter.value - passed_before,
        }

    return run


def _exe_reader(build="2801"):
    exe = builds.by_id(build).find_exe()
    assert exe is not None, f"the {build} executable is not installed"
    import pefile
    pe = pefile.PE(str(exe), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase

    def read(va, length):
        with open(exe, "rb") as handle:
            handle.seek(pe.get_offset_from_rva(va - base))
            return handle.read(length)

    return read


def _expected_addresses():
    hooks = {hook["id"]: hook for hook in native_mods.load_manifest(build="2801")["hooks"]}
    assert HOOK_ID in hooks, f"{HOOK_ID} missing from the 2801 manifest"
    hook = hooks[HOOK_ID]
    assert hook["mod"] == "lookup_guard"
    assert hook["entry"] == "function"
    assert hook.get("builds") == ["2801"]
    assert hook["original_export"] == "PEBBLE_ORIGINAL_LOOKUP_GUARD_2801"
    assert hook["trampoline_export"] == "PEBBLE_TRAMP_LOOKUP_GUARD_2801"
    assert hook.get("exclude_patches") == []
    assert int(hook["hook_va"], 16) == HOOK_VA
    assert bytes.fromhex(hook["original"]) == ORIGINAL
    assert int(hook["resume_va"], 16) == RESUME_VA == HOOK_VA + len(ORIGINAL)
    read = _exe_reader("2801")
    # The displaced prologue and its resume.
    assert read(HOOK_VA, len(ORIGINAL)) == ORIGINAL, "the displaced prologue"
    assert read(RESUME_VA, 4) == bytes.fromhex("56575553"), \
        "push rsi; push rdi; push rbp; push rbx"
    # The key-object load, the key-word load and the faulting compare.
    assert read(KEY_READ_VA, 4) == bytes.fromhex("4c8b6a10"), "mov r13, [rdx+0x10]"
    assert read(KEY_WORD_VA, 4) == bytes.fromhex("498b4500"), "mov rax, [r13]"
    assert read(FAULT_VA, 3) == bytes.fromhex("483b08"), "cmp rcx, [rax]"
    # The not-found path: the three qword stores and the early return's rax.
    assert read(NOT_FOUND_VA, 7) == bytes.fromhex("48c70600000000"), \
        "mov qword ptr [rsi], 0"
    assert read(NOT_FOUND_VA + 7, 8) == bytes.fromhex("48c7460804000000"), \
        "mov qword ptr [rsi+8], 4"
    assert read(NOT_FOUND_VA + 15, 8) == bytes.fromhex("48c7461000000000"), \
        "mov qword ptr [rsi+0x10], 0"
    assert read(NOT_FOUND_VA + 23, 3) == bytes.fromhex("4889f0"), "mov rax, rsi"
    return {"hook": HOOK_VA, "resume": RESUME_VA, "key_offset": KEY_OFFSET}


def _native_addresses(dll):
    lib = ctypes.WinDLL(str(dll))

    def read64(name):
        return ctypes.cast(getattr(lib, name), ctypes.POINTER(ctypes.c_uint64))[0]

    def run():
        assert read64("PEBBLE_TRAMP_LOOKUP_GUARD_2801") != 0, "the 2801 trampoline is null"
        # Touched: the continuation sled slot (0 until the launcher writes it)
        # and both counters.
        assert read64("PEBBLE_ORIGINAL_LOOKUP_GUARD_2801") >= 0
        assert read64("PEBBLE_LOOKUP_GUARD_DBG_NULL") >= 0
        assert read64("PEBBLE_LOOKUP_GUARD_DBG_PASSED") >= 0
        return {
            "hook": read64("PEBBLE_LOOKUP_GUARD_HOOK_VA_2801"),
            "resume": read64("PEBBLE_LOOKUP_GUARD_RESUME_VA_2801"),
            "key_offset": read64("PEBBLE_LOOKUP_GUARD_KEY_OFFSET_2801"),
        }

    return run


HOOKS = {
    "lookup_guard.null_identity@2801": {
        "cases": CASES,
        "expected": _expected,
        "native": _native,
        "compare": ("action", "rax", "result", "null_delta", "passed_delta"),
    },
    "lookup_guard.addresses@2801": {
        "cases": [("hook site and constants",)],
        "expected": _expected_addresses,
        "native": _native_addresses,
        "compare": ("hook", "resume", "key_offset"),
    },
}
