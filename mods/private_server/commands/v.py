"""Private emulator visibility policy for an opt-in spectator request.

This reduces roster, pose and outfit broadcasts; it cannot guarantee that a
connected client discards previously cached avatars or that other features do
not reveal the player.
"""


def hidden(player, enabled):
    return enabled and player.get("mode") == "spectator"


def visible_to(player, viewer, enabled):
    return player.get("id") == viewer.get("id") or not hidden(player, enabled)


def toggle_mode(state):
    """For custom clients sending a chat /v; ordinary clients intercept it."""
    if state.get("mode") == "spectator":
        return state.pop("v_return_mode", "creative")
    state["v_return_mode"] = state.get("mode") if state.get("mode") in ("survival", "creative") else "creative"
    return "spectator"
