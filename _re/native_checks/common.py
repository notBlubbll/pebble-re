"""Helpers shared by the per-mod native checks (``_re/native_checks`` and
native-mod-owned ``native_check*.py`` files).

Keep this module import-light: a check file may run without unicorn installed
as long as its own cases do not need it (unicorn is imported inside the
assembly runner, exactly like the oracle tests).
"""
import ctypes


def map_memory(machine, address, size):
    """Map ``[address, address+size)`` in a unicorn machine, ignoring overlaps."""
    try:
        machine.mem_map(address, size)
    except Exception:
        pass  # already mapped (overlapping page)


def load_dll(dll):
    """Load the built native mod DLL for ctypes callers."""
    return ctypes.WinDLL(str(dll))
