#!/usr/bin/env python3
"""Targeted angr helper for the 1602 Pebble client (45.6 MB x86-64 Rust PE).

angr is a *symbolic/static* toolkit, not a live debugger. This helper keeps every
analysis scoped (auto_load_libs=False, region-limited CFG) so it can be used on a
large Rust binary without a whole-program CFGFast.

Requires the dedicated venv (see docs/tooling/RETOOLS.md):
    C:\\Users\\User\\Desktop\\EXPERIMENTS\\PEBBLE\\tools\\angr-venv\\Scripts\\python.exe

Examples:
    python _re/angr_tool.py decompile --addr 0x14171f4e0
    python _re/angr_tool.py cfg --start 0x140643960 --size 0x800
    python _re/angr_tool.py xrefs-to --addr 0x14171f4e0
    python _re/angr_tool.py xrefs-to --disp 0x14df9
    python _re/angr_tool.py symexec --start 0x140a48014 --target 0x140a4844a \
        --symbolic-reg rcx --max-steps 2000 --timeout 600

Every subcommand runs in a child process with a hard timeout, prints wall-clock
timings and peak RSS, and fails loudly (exit code 2) on an unsupported image base
or a binary hash mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import multiprocessing as mp
import os
import struct
import sys
import time
import traceback

IMAGE_BASE = 0x140000000
EXPECTED_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
DEFAULT_EXE = r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe"
FALLBACK_EXE = r"C:\Users\User\AppData\Local\Temp\opencode\fake_local\Programs\Pebble\Pebble.exe"


class ToolError(Exception):
    """Expected, user-facing failure (bad path, wrong build, unsupported base)."""


# --------------------------------------------------------------------------- #
# image checks
# --------------------------------------------------------------------------- #
def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _pe_image_base(path: str) -> int:
    with open(path, "rb") as f:
        dos = f.read(0x40)
        if dos[:2] != b"MZ":
            raise ToolError(f"{path} is not a PE file (missing MZ header)")
        e_lfanew = struct.unpack_from("<I", dos, 0x3C)[0]
        f.seek(e_lfanew)
        nt = f.read(0x100)
        if nt[:4] != b"PE\0\0":
            raise ToolError(f"{path} is not a PE file (missing PE signature)")
        magic = struct.unpack_from("<H", nt, 0x18)[0]
        if magic == 0x20B:  # PE32+
            return struct.unpack_from("<Q", nt, 0x18 + 0x18)[0]
        if magic == 0x10B:  # PE32
            return struct.unpack_from("<I", nt, 0x18 + 0x1C)[0]
        raise ToolError(f"{path}: unknown optional-header magic 0x{magic:x}")


def check_binary(path: str, allow_mismatch: bool, expected_base: int) -> None:
    if not os.path.isfile(path):
        raise ToolError(
            f"binary not found: {path}\n"
            f"  hint: the 1602 client is usually at {DEFAULT_EXE}\n"
            f"        fallback copy: {FALLBACK_EXE}"
        )
    base = _pe_image_base(path)
    if base != expected_base:
        raise ToolError(
            f"unsupported image base 0x{base:x} (this tool assumes 0x{expected_base:x}).\n"
            "  VAs documented in this repo are image-base VAs of the 1602 build; a\n"
            "  different base means a different build or a rebased image. Pass\n"
            "  --base 0x... only if you know the addresses you use are relative to it."
        )
    digest = _sha256(path)
    if digest != EXPECTED_SHA256 and not allow_mismatch:
        raise ToolError(
            f"binary hash mismatch for {path}\n"
            f"  expected {EXPECTED_SHA256}\n"
            f"  got      {digest}\n"
            "  This tool is calibrated for the 1602 build. Use --allow-mismatch to\n"
            "  analyze another build anyway (addresses may not match the docs)."
        )


# --------------------------------------------------------------------------- #
# angr helpers (run in the child process)
# --------------------------------------------------------------------------- #
def _load_project(path: str, expected_base: int):
    import angr

    t0 = time.perf_counter()
    project = angr.Project(path, auto_load_libs=False)
    obj = project.loader.main_object
    mapped = obj.mapped_base
    delta = mapped - expected_base
    print(f"[angr] loaded {os.path.basename(path)} in {time.perf_counter() - t0:.1f}s "
          f"(mapped_base=0x{mapped:x}, delta=0x{delta:x})", flush=True)
    return project, delta


def _translate(addr: int, delta: int) -> int:
    return addr + delta


def _untranslate(addr: int, delta: int) -> int:
    return addr - delta


def _fmt_func(func) -> str:
    return f"{func.name} @ 0x{func.addr:x} ({len(list(func.block_addrs))} blocks)"


def _build_region_cfg(project, start: int, size: int):
    """CFGFast limited to [start, start+size) with the function start seeded."""
    t0 = time.perf_counter()
    cfg = project.analyses.CFGFast(
        regions=[(start, start + size)],
        function_starts=[start],
        normalize=True,
        data_references=True,
        resolve_indirect_jumps=True,
        force_complete_scan=False,
    )
    dt = time.perf_counter() - t0
    print(f"[angr] region CFG 0x{start:x}..0x{start + size:x}: "
          f"{len(cfg.kb.functions)} functions, {dt:.1f}s", flush=True)
    return cfg


def _find_func(cfg, addr: int):
    func = cfg.kb.functions.function(addr=addr)
    if func is None:
        func = cfg.kb.functions.floor_func(addr)
    if func is None:
        raise ToolError(
            f"no function found at or below 0x{addr:x} in the region CFG; "
            "try a larger --region or a start address that is a function entry"
        )
    return func


def cmd_decompile(args, delta: int) -> int:
    project, delta = _load_project(args.exe, IMAGE_BASE)
    start = _translate(args.addr, delta)
    cfg = _build_region_cfg(project, start, args.region)
    func = _find_func(cfg, start)
    print(f"[angr] decompiling {_fmt_func(func)}", flush=True)

    t0 = time.perf_counter()
    try:
        dec = project.analyses.Decompiler(func, cfg=cfg.model)
    except TypeError:  # older/newer signature
        dec = project.analyses.Decompiler(func)
    dt = time.perf_counter() - t0
    text = dec.codegen.text if getattr(dec, "codegen", None) is not None else None
    if not text:
        raise ToolError(
            f"decompiler produced no output for 0x{args.addr:x} after {dt:.1f}s; "
            "the function may be unreachable/indirect-only in the region CFG"
        )
    print(f"[angr] decompiled in {dt:.1f}s ({len(text.splitlines())} lines)\n")
    print(text)
    return 0


def cmd_cfg(args, delta: int) -> int:
    project, delta = _load_project(args.exe, IMAGE_BASE)
    start = _translate(args.start, delta)
    cfg = _build_region_cfg(project, start, args.size)
    funcs = sorted(cfg.kb.functions.values(), key=lambda f: f.addr)
    for func in funcs:
        blocks = list(func.block_addrs)
        print(f"  0x{_untranslate(func.addr, delta):x}  {func.name}  blocks={len(blocks)}")
    edges = sum(len(b.successors) for b in cfg.graph.nodes())
    print(f"[angr] total blocks={len(cfg.graph.nodes())} edges={edges}")
    return 0


def _text_sections(project):
    for sec in project.loader.main_object.sections:
        if sec.is_executable and sec.memsize:
            yield sec.vaddr, sec.memsize


def _raw_disp_hits(project, disp: int):
    """All VAs of the little-endian disp32 in executable sections (fast C scan)."""
    needle = struct.pack("<I", disp & 0xFFFFFFFF)
    for vaddr, size in _text_sections(project):
        data = project.loader.memory.load(vaddr, size)
        off = data.find(needle)
        while off != -1:
            yield vaddr + off
            off = data.find(needle, off + 1)


def cmd_xrefs(args, delta: int) -> int:
    import capstone
    import re

    project, delta = _load_project(args.exe, IMAGE_BASE)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    hits = 0
    t0 = time.perf_counter()
    if args.disp is not None:
        # Fast path: raw disp32 scan, then decode a small window around each hit
        # with full detail to recover base register and access flags.
        md.detail = True
        disp = args.disp
        seen = set()
        for hit in _raw_disp_hits(project, disp):
            lo = max(0, hit - 16)
            try:
                window = project.loader.memory.load(lo, 40)
            except Exception:  # noqa: BLE001 - window may cross a section end
                window = project.loader.memory.load(lo, 16)
            for insn in md.disasm(window, lo):
                for op in insn.operands:
                    if op.type != capstone.x86.X86_OP_MEM or op.mem.disp != disp:
                        continue
                    key = (insn.address, insn.mnemonic, insn.op_str)
                    if key in seen:
                        continue
                    seen.add(key)
                    base = insn.reg_name(op.mem.base) or "-"
                    idx = insn.reg_name(op.mem.index) or "-"
                    access = ("R" if op.access & capstone.CS_AC_READ else "") + \
                             ("W" if op.access & capstone.CS_AC_WRITE else "")
                    print(f"  disp 0x{disp:x}: 0x{_untranslate(insn.address, delta):x}  "
                          f"{insn.mnemonic} {insn.op_str}  [{base}+0x{disp:x}"
                          f"{'+' + idx if idx != '-' else ''}] access={access or '?'}")
                    hits += 1
    else:
        # Full .text decode, but without capstone detail (much cheaper): match the
        # absolute target in the printed operand text, or resolve rip-relative disp.
        md.detail = False
        target = _translate(args.addr, delta)
        hex_target = f"0x{target:x}"
        rip_re = re.compile(r"rip\s*([+-])\s*0x([0-9a-f]+)")
        for vaddr, size in _text_sections(project):
            code = project.loader.memory.load(vaddr, size)
            for insn in md.disasm(code, vaddr):
                kind = None
                if hex_target in insn.op_str:
                    kind = "imm/text"
                else:
                    m = rip_re.search(insn.op_str)
                    if m:
                        disp = int(m.group(2), 16)
                        if m.group(1) == "-":
                            disp = -disp
                        if insn.address + insn.size + disp == target:
                            kind = "rip"
                if kind:
                    print(f"  xref 0x{_untranslate(insn.address, delta):x}  "
                          f"{insn.mnemonic} {insn.op_str}  ({kind})")
                    hits += 1
    print(f"[angr] scanned .text in {time.perf_counter() - t0:.1f}s, {hits} hit(s)")
    return 0


def cmd_symexec(args, delta: int) -> int:
    import angr
    import claripy

    project, delta = _load_project(args.exe, IMAGE_BASE)
    start = _translate(args.start, delta)
    target = _translate(args.target, delta) if args.target is not None else None
    avoid = [_translate(a, delta) for a in args.avoid]

    state = project.factory.entry_state(addr=start)
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_MEMORY)
    state.options.add(angr.options.ZERO_FILL_UNCONSTRAINED_REGISTERS)

    symbolic_regs = {}
    for name in args.symbolic_reg:
        sym = claripy.BVS(f"sym_{name}", 64, explicit_name=True)
        setattr(state.regs, name, sym)
        symbolic_regs[name] = sym
    symbolic_mem = {}
    for spec in args.symbolic_mem:
        addr_s, size_s = spec.split(":")
        mem_addr = _translate(int(addr_s, 0), delta)
        size = int(size_s, 0)
        sym = claripy.BVS(f"sym_mem_{mem_addr:x}", size * 8, explicit_name=True)
        state.memory.store(mem_addr, sym)
        symbolic_mem[mem_addr] = (sym, size)

    simgr = project.factory.simulation_manager(state)
    steps = {"n": 0}

    class _StepLimit(Exception):
        pass

    def step_func(smg):
        steps["n"] += 1
        if steps["n"] >= args.max_steps:
            raise _StepLimit()
        return smg

    t0 = time.perf_counter()
    try:
        if target is not None:
            simgr.explore(find=target, avoid=avoid, step_func=step_func)
        else:
            simgr.explore(avoid=avoid, step_func=step_func)
    except _StepLimit:
        print(f"[angr] max-steps {args.max_steps} reached, stopping", flush=True)
    dt = time.perf_counter() - t0

    print(f"[angr] explored {steps['n']} step(s) in {dt:.1f}s: "
          f"active={len(simgr.active)} found={len(simgr.found)} "
          f"deadended={len(simgr.deadended)} errored={len(simgr.errored)}")
    if target is not None:
        if not simgr.found:
            print("[angr] no target state found (increase --max-steps/--timeout or relax --avoid)")
            return 1
        found = simgr.found[0]
        print(f"[angr] target reached at 0x{_untranslate(found.addr, delta):x}")
    else:
        if not simgr.deadended:
            print("[angr] no deadended state to dump")
            return 1
        found = simgr.deadended[0]
        print(f"[angr] deadended at 0x{_untranslate(found.addr, delta):x}")
    for name, sym in symbolic_regs.items():
        try:
            val = found.solver.eval(sym)
            print(f"  {name} = 0x{val:x}")
        except Exception as exc:  # unconstrained / too complex
            print(f"  {name} = <unsolved: {exc}>")
    for mem_addr, (sym, size) in symbolic_mem.items():
        try:
            val = found.solver.eval(sym, cast_to=bytes)
            print(f"  mem[0x{_untranslate(mem_addr, delta):x}:{size}] = {val!r}")
        except Exception as exc:
            print(f"  mem[0x{_untranslate(mem_addr, delta):x}:{size}] = <unsolved: {exc}>")
    if args.dump_constraints:
        print("[angr] constraints:")
        for con in found.solver.constraints:
            print(f"  {con}")
    return 0


def cmd_rust_decompile(args, delta: int) -> int:
    """Oxidizer pipeline (angr >= 10.0.9): region CFG -> Rust analyses -> Rust codegen."""
    from angr.enums import Flavors

    project, delta = _load_project(args.exe, IMAGE_BASE)
    if args.rustc_version:
        project.rustc_version = args.rustc_version
        print(f"[angr] rustc_version forced to {args.rustc_version}")
    start = _translate(args.addr, delta)
    cfg = _build_region_cfg(project, start, args.region)
    func = _find_func(cfg, start)

    if not args.no_symbol_recovery:
        t0 = time.perf_counter()
        try:
            recovery = project.analyses.RustSymbolRecovery()
            print(f"[angr] RustSymbolRecovery: {time.perf_counter() - t0:.1f}s "
                  f"(matched {recovery.matched_count} std functions, "
                  f"sig dir {os.path.basename(str(recovery.best_sig_dir))})")
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"[angr] RustSymbolRecovery FAILED after {time.perf_counter() - t0:.1f}s: {exc!r}")
    if not args.no_type_db:
        t0 = time.perf_counter()
        try:
            project.analyses.TypeDBLoader()
            print(f"[angr] TypeDBLoader: {time.perf_counter() - t0:.1f}s")
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"[angr] TypeDBLoader FAILED after {time.perf_counter() - t0:.1f}s: {exc!r}")
    print(f"[angr] rustc_version={project.rustc_version}")

    t0 = time.perf_counter()
    dec = project.analyses.Decompiler(func, cfg=cfg, flavor=Flavors.RUST_FLAVOR)
    dt = time.perf_counter() - t0
    text = dec.codegen.text if getattr(dec, "codegen", None) is not None else None
    if not text:
        raise ToolError(f"Rust decompiler produced no output for 0x{args.addr:x} after {dt:.1f}s")
    print(f"[angr] Rust-decompiled {_fmt_func(func)} in {dt:.1f}s ({len(text.splitlines())} lines)\n")
    print(text)
    return 0


# --------------------------------------------------------------------------- #
# process supervisor: timeout + peak RSS
# --------------------------------------------------------------------------- #
_HANDLERS = {
    "decompile": cmd_decompile,
    "rust-decompile": cmd_rust_decompile,
    "cfg": cmd_cfg,
    "xrefs-to": cmd_xrefs,
    "symexec": cmd_symexec,
}


def _worker(conn, args, delta: int, cmd: str) -> None:
    try:
        rc = _HANDLERS[cmd](args, delta)
        conn.send(("ok", rc))
    except ToolError as exc:
        conn.send(("error", str(exc)))
    except Exception:  # noqa: BLE001 - report the traceback to the parent
        conn.send(("crash", traceback.format_exc()))
    finally:
        conn.close()


def run_supervised(args, delta: int, cmd: str) -> int:
    import psutil

    ctx = mp.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_worker, args=(child_conn, args, delta, cmd), daemon=True)
    t0 = time.perf_counter()
    proc.start()
    child_conn.close()
    peak = 0
    timed_out = False
    try:
        ps = psutil.Process(proc.pid)
        while True:
            if parent_conn.poll(0.2):
                break
            if not proc.is_alive():
                break
            try:
                peak = max(peak, ps.memory_info().rss)
                for ch in ps.children(recursive=True):
                    peak = max(peak, ch.memory_info().rss)
            except psutil.Error:
                pass
            if time.perf_counter() - t0 > args.timeout:
                timed_out = True
                break
    finally:
        if timed_out:
            try:
                for ch in psutil.Process(proc.pid).children(recursive=True):
                    ch.kill()
            except psutil.Error:
                pass
            proc.kill()
        proc.join(10)

    elapsed = time.perf_counter() - t0
    print(f"\n[angr_tool] wall={elapsed:.1f}s peak_rss={peak / (1 << 20):.0f} MB")
    if timed_out:
        print(f"[angr_tool] TIMEOUT after {args.timeout:.0f}s (--timeout); "
              "analysis was killed. Narrow the region/start or raise --timeout.")
        return 3
    if not parent_conn.poll(5):
        print("[angr_tool] child exited without a result (crash?). Re-run without "
              "the supervisor for the raw traceback.")
        return 1
    status, payload = parent_conn.recv()
    if status == "ok":
        return payload
    if status == "error":
        print(f"[angr_tool] ERROR: {payload}")
        return 2
    print("[angr_tool] CRASH:\n" + payload)
    return 1


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--exe", default=DEFAULT_EXE, help=f"target PE (default: {DEFAULT_EXE})")
    p.add_argument("--base", type=lambda s: int(s, 0), default=IMAGE_BASE,
                   help="expected image base for the VAs you pass (default 0x140000000)")
    p.add_argument("--allow-mismatch", action="store_true",
                   help="do not enforce the pinned 1602 SHA-256")
    p.add_argument("--timeout", type=float, default=180.0,
                   help="hard wall-clock limit in seconds for the analysis (default 180)")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("decompile", help="region CFG around one function, then Decompiler")
    _common(p)
    p.add_argument("--addr", type=lambda s: int(s, 0), required=True)
    p.add_argument("--region", type=lambda s: int(s, 0), default=0x2000,
                   help="bytes of code to lift around --addr (default 0x2000)")
    p.set_defaults(handler=cmd_decompile)

    p = sub.add_parser("rust-decompile",
                       help="Oxidizer Rust pipeline: region CFG + Rust analyses + Rust codegen")
    _common(p)
    p.add_argument("--addr", type=lambda s: int(s, 0), required=True)
    p.add_argument("--region", type=lambda s: int(s, 0), default=0x2000,
                   help="bytes of code to lift around --addr (default 0x2000)")
    p.add_argument("--rustc-version", default=None,
                   help="force project.rustc_version (e.g. 1.93.0) to skip FLIRT version detection")
    p.add_argument("--no-symbol-recovery", action="store_true")
    p.add_argument("--no-type-db", action="store_true")
    p.set_defaults(handler=cmd_rust_decompile)

    p = sub.add_parser("cfg", help="region-limited CFGFast")
    _common(p)
    p.add_argument("--start", type=lambda s: int(s, 0), required=True)
    p.add_argument("--size", type=lambda s: int(s, 0), default=0x1000)
    p.set_defaults(handler=cmd_cfg)

    p = sub.add_parser("xrefs-to", help="static xref scan (capstone, no CFG)")
    _common(p)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--addr", type=lambda s: int(s, 0), help="absolute/rip-relative xrefs to this VA")
    g.add_argument("--disp", type=lambda s: int(s, 0),
                   help="memory operands with this displacement, e.g. 0x14df9")
    p.set_defaults(handler=cmd_xrefs)

    p = sub.add_parser("symexec", help="symbolic execution skeleton")
    _common(p)
    p.add_argument("--start", type=lambda s: int(s, 0), required=True)
    p.add_argument("--target", type=lambda s: int(s, 0), default=None,
                   help="find address; omit to run to the first deadended state")
    p.add_argument("--avoid", type=lambda s: int(s, 0), action="append", default=[])
    p.add_argument("--symbolic-reg", action="append", default=[],
                   help="register name to make a 64-bit symbolic value (repeatable)")
    p.add_argument("--symbolic-mem", action="append", default=[], metavar="ADDR:SIZE",
                   help="symbolic bytes at a concrete address (repeatable)")
    p.add_argument("--max-steps", type=int, default=2000)
    p.add_argument("--dump-constraints", action="store_true")
    p.set_defaults(handler=cmd_symexec)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        check_binary(args.exe, args.allow_mismatch, args.base)
    except ToolError as exc:
        print(f"[angr_tool] ERROR: {exc}", file=sys.stderr)
        return 2
    delta = 0  # validated: the PE is based at args.base; angr maps it there too
    cmd = args.cmd
    del args.handler  # function object: keep it out of the spawned child's args
    return run_supervised(args, delta, cmd)


if __name__ == "__main__":
    sys.exit(main())
