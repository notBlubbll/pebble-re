"""Fail-closed private-emulator /test placeholder, not a working realm switch."""


def reject_page(state, message):
    """Discard private snapshot data; reject once per sequential page batch."""
    idx, total = message.get("index"), message.get("total")
    reject = (type(idx) is int and idx == 0) or not state.get("discarding_test_realm")
    state["discarding_test_realm"] = not (
        type(idx) is int and type(total) is int and 0 <= idx == total - 1)
    if reject:
        return {"type": "test_realm_rejected",
                "reason": "Private test realms are not implemented on this local server."}
    return None
