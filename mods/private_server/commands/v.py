"""Private emulator visibility policy for an opt-in spectator request.

This reduces roster, pose and outfit broadcasts; it cannot guarantee that a
connected client discards previously cached avatars or that other features do
not reveal the player.

A stock client consumes `/v` locally and prints "That command is unavailable in
this session.", so it never reaches the server. The clientside bridge rewrites
that one token into a ping carrying PING_NONCE; the server treats that exact
nonce as the toggle and never answers it with a pong.
"""

# Reserved trigger carried by an ordinary ping. A ping is a harmless message on
# any other server: it only earns a pong.
PING_NONCE = 0x504256414E495348


def is_toggle_ping(message):
    nonce = message.get("nonce")
    return type(nonce) is int and nonce == PING_NONCE


def hidden(player, enabled):
    return enabled and player.get("mode") == "spectator"


def view_mode(player, enabled):
    """The mode this client is told to render while the server keeps its own.

    A vanished player is a server-side spectator but must stay in creative
    locally, otherwise /v would drop the client into spectator itself.
    """
    return "creative" if hidden(player, enabled) else None


def visible_to(player, viewer, enabled):
    return player.get("id") == viewer.get("id") or not hidden(player, enabled)


def toggle_mode(state):
    """For custom clients sending a chat /v; ordinary clients intercept it."""
    if state.get("mode") == "spectator":
        return state.pop("v_return_mode", "creative")
    state["v_return_mode"] = state.get("mode") if state.get("mode") in ("survival", "creative") else "creative"
    return "spectator"
