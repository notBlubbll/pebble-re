"""Alignment and register-fidelity check for the mid-function (`Entry::Jmp`) trampoline.

This is a **shape** check, not a port of a mod stub: it emulates the real
compiled trampoline bytes of the probe in
``mods/native/pebble_native/src/probe.rs`` (which registers no hook, so it can
never be installed in a game) with unicorn, at hook sites whose ``rsp % 16`` is
0 and 8 - the two parities a mid-function entry can have - and with a fake
handler that spills xmm registers with aligned ``movaps``, uses the stack and
clobbers ``xmm0`` / ``xmm6``.

The model answer is trivial by design: the game must see *exactly* the
hook-site registers, flags and ``rsp`` at the continuation sled, and the same
state at the skip target for ``ACTION_SKIP`` - with nothing written above the
hook-site ``rsp`` and the handler's own frame 16-byte aligned.
"""
from _re.native_checks.common import (emulate_jmp_trampoline,
                                      expected_jmp_trampoline)

HOOK_ID = "jmp_entry.trampoline"

CASES = [
    # (label, alignment, skip)
    ("continue rsp%16==0", 0, False),
    ("continue rsp%16==8", 8, False),
    ("skip rsp%16==0", 0, True),
    ("skip rsp%16==8", 8, True),
]

# Fields compared: the decision, full register/flag fidelity, the restored
# stack pointer, an untouched game stack and the handler's call alignment.
COMPARE = ("path", "rsp_restored", "flags", "gprs_restored", "xmm_restored",
           "stack_intact", "handler_rsp_mod16")


def _native(dll):
    def run(alignment, skip):
        return emulate_jmp_trampoline(dll, alignment, skip)
    return run


HOOKS = {
    HOOK_ID: {
        "cases": CASES,
        "expected": expected_jmp_trampoline,
        "native": _native,
        "compare": COMPARE,
    },
}
