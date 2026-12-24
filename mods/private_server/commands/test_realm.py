"""Private-emulator `/test` realm switch, opt-in.

Default is fail-closed: snapshot pages are discarded and one
`test_realm_rejected` is sent per sequential batch, so a client cannot be moved
into a realm this server does not implement.

With `PEBBLE_MOD_TEST_REALM=1` the pages are accepted and a single
`test_realm_changing` is sent after the last page of a batch. That is what makes
the client's own local `/test` scenario run: the client builds and owns the
scenario, this server only stops refusing the switch. The same flag also makes
`pong_nonce` answer the sign-in `PBTEST\0\x03` ping with nonce+1
(`PBTEST\0\x04`), the client's `/test` owner signal (mirrors C# `PongNonce`;
not yet proven live).

It is not a hosted test world. Nothing is stored, no realm is created, and the
return path relies on the client restoring the realm it saved before the switch.
"""


def _batch(message):
    idx, total = message.get("index"), message.get("total")
    if type(idx) is int and type(total) is int and 0 <= idx < total:
        return idx, total
    return None


def handle_pages(state, message, enabled=False):
    """Return the reply for one snapshot page, or None.

    Fail-closed (`enabled` false) behaves exactly like before: one rejection per
    sequential page batch, and a new index 0 allows a retry.
    """
    if not enabled:
        idx, total = message.get("index"), message.get("total")
        reject = (type(idx) is int and idx == 0) or not state.get("discarding_test_realm")
        state["discarding_test_realm"] = not (
            type(idx) is int and type(total) is int and 0 <= idx == total - 1)
        if reject:
            return {"type": "test_realm_rejected",
                    "reason": "Private test realms are not implemented on this local server."}
        return None

    batch = _batch(message)
    if batch is None:
        # Malformed or reordered: refuse rather than half-accept a switch.
        state.pop("test_realm_batch", None)
        return {"type": "test_realm_rejected",
                "reason": "Private test realms need a well-formed snapshot batch."}
    idx, total = batch
    if idx == 0 or state.get("test_realm_batch") != total:
        state["test_realm_batch"] = total
    if idx == total - 1:
        state.pop("test_realm_batch", None)
        return {"type": "test_realm_changing"}
    return None
