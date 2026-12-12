"""Headless Binary Ninja session helper.

Bootstraps the bundled BN 5.3 Personal core from the embedded Python, unlocks the
license the same way the GUI does (BNInitUI magic), and exposes a small session API
for the _re tooling. Import this, do not re-implement the bootstrap.

    from bnlib import open_session
    with open_session(r"...\\Pebble.exe") as s:
        print(s.decompile(0x140001020))

Run with the BN interpreter:
    <install>\\plugins\\python\\python.exe
"""
import ctypes
import os
import struct
import sys
import threading

BN_INSTALL = os.environ.get("BN_INSTALL", r"C:\Users\User\AppData\Local\Programs\Vector35\BinaryNinja")
BN_PY = os.path.join(BN_INSTALL, "plugins", "python", "python.exe")
BN_DLL = os.path.join(BN_INSTALL, "binaryninjacore.dll")
BN_PY_PATH = os.path.join(BN_INSTALL, "python")

_bn = None
_core = None
_lock = threading.RLock()


class Session:
    """One open BinaryView. All BN calls are serialized by a lock."""

    def __init__(self, path, update_analysis=True):
        self.path = os.path.abspath(path)
        self.bv = _bn.load(self.path, update_analysis=False)
        if update_analysis:
            self._run_analysis()

    def _run_analysis(self, timeout=900):
        import time

        state = _bn.AnalysisState
        self.bv.update_analysis()
        deadline = time.time() + timeout
        seen = False
        idle = 0
        while time.time() < deadline:
            current = self.bv.analysis_progress.state
            if current != state.InitialState:
                seen = True
            idle = idle + 1 if current == state.IdleState else 0
            if seen and idle >= 4:
                return
            time.sleep(0.25)

    # -- views ------------------------------------------------------------
    def decompile(self, addr, level="hlil"):
        with _lock:
            func = self._func(addr)
            if func is None:
                raise KeyError(f"no function at {addr:#x}")
            il = {"hlil": func.hlil, "mlil": func.mlil, "llil": func.llil}.get(level)
            if il is None:
                raise ValueError(f"bad level {level!r}")
            return "\n".join(str(line) for line in il.instructions) if il else ""

    def disasm(self, addr, count=80):
        with _lock:
            lines = []
            for _ in range(count):
                text = self.bv.get_disassembly(addr)
                if not text:
                    break
                lines.append(f"{addr:#x}  {text}")
                addr += self.bv.get_instruction_length(addr) or 1
            return "\n".join(lines)

    def funcs(self, query=None, limit=200):
        with _lock:
            out = []
            for f in self.bv.functions:
                if query and query.lower() not in f.name.lower():
                    continue
                try:
                    blocks = len(f.basic_blocks)
                except Exception:
                    blocks = -1
                out.append(f"{f.start:#x}  {f.name}  ({blocks} blocks)")
                if len(out) >= limit:
                    break
            return out

    def xrefs(self, addr):
        with _lock:
            out = []
            for ref in self.bv.get_code_refs(addr):
                fn = self.bv.get_function_at(ref.address)
                out.append(f"{ref.address:#x}  in {fn.name if fn else '<none>'}")
            for ref in self.bv.get_data_refs(addr):
                out.append(f"{ref:#x}  data ref")
            return out

    def strings(self, needle, limit=100):
        with _lock:
            data = needle.encode()
            out = []
            addr = self.bv.start
            while len(out) < limit:
                addr = self.bv.find_next_data(addr, data)
                if addr is None:
                    break
                raw = self.bv.read(addr, 160).split(b"\0")[0]
                out.append(f"{addr:#x}  {raw.decode('latin1')!r}")
                addr += 1
            return out

    def imports(self):
        with _lock:
            return [f"{sym.address:#x}  {sym.name}" for sym in self.bv.get_symbols() if sym.type.name == "ImportSymbol"]

    def dump(self, out_dir, addrs):
        """Decompile addresses to <out_dir>/<name>__<addr>.c, return written paths."""
        os.makedirs(out_dir, exist_ok=True)
        written = []
        for addr in addrs:
            func = self._func(addr)
            if func is None:
                continue
            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in func.name)
            path = os.path.join(out_dir, f"{safe}__{addr:x}.c")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f"// {func.name} @ {addr:#x}  ({self.path})\n")
                fh.write(str(func.hlil))
            written.append(path)
        return written

    def save(self, db_path=None):
        with _lock:
            target = db_path or (self.path + ".bndb")
            self.bv.save(target)
            return target

    def _func(self, addr):
        func = self.bv.get_function_at(addr)
        if func is None:
            func = next(iter(self.bv.get_functions_containing(addr)), None)
        return func

    def close(self):
        with _lock:
            self.bv.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _find_initui_magic():
    """Read the BNInitUI magic immediate out of the DLL (movabs rax, imm64)."""
    data = open(BN_DLL, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    coff = pe + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    optsz = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic_kind = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic_kind == 0x20B else 96)
    exp_rva = struct.unpack_from("<I", data, dd)[0]
    secs = []
    so = opt + optsz
    for _ in range(nsec):
        vs, va, rs, rp = struct.unpack_from("<IIII", data, so + 8)
        secs.append((va, vs, rp, rs))
        so += 40

    def r2o(rva):
        for va, vs, rp, rs in secs:
            if va <= rva < va + max(vs, rs):
                return rva - va + rp
        return None

    eo = r2o(exp_rva)
    _, _, _, _, _, _, nfuncs, nnames, af, an, ao = struct.unpack_from("<IIHHIIIIIII", data, eo)
    names_off, ords_off, funcs_off = r2o(an), r2o(ao), r2o(af)
    for i in range(nnames):
        name_off = r2o(struct.unpack_from("<I", data, names_off + 4 * i)[0])
        end = data.index(b"\0", name_off)
        if data[name_off:end] != b"BNInitUI":
            continue
        ordinal = struct.unpack_from("<H", data, ords_off + 2 * i)[0]
        fn_rva = struct.unpack_from("<I", data, funcs_off + 4 * ordinal)[0]
        fn_off = r2o(fn_rva)
        for j in range(fn_off, fn_off + 64):
            if data[j] == 0x48 and data[j + 1] == 0xB8:  # movabs rax, imm64
                return struct.unpack_from("<Q", data, j + 2)[0]
    raise RuntimeError("BNInitUI magic not found")


def init():
    """Load the bindings and validate the license in-process. Idempotent."""
    global _bn, _core
    with _lock:
        if _bn is not None:
            return _bn
        sys.path.insert(0, BN_PY_PATH)
        import binaryninja as bn

        _core = ctypes.CDLL(BN_DLL)
        result = _core.BNInitUI(ctypes.c_uint64(_find_initui_magic()))
        if result != 1 or not _core.BNIsLicenseValidated():
            raise RuntimeError(f"BN license did not validate (BNInitUI -> {result})")
        _core.BNGetLicensedUserEmail.restype = ctypes.c_char_p
        _bn = bn
        return bn


def open_session(path, update_analysis=True):
    init()
    return Session(path, update_analysis=update_analysis)


def license_email():
    init()
    return _core.BNGetLicensedUserEmail().decode()
