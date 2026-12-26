"""Build _re/server_exp.py: server.py + a scripted portal experiment sequence."""
import re

src = open("_re/server.py", encoding="utf-8").read()
# auto portal -> immediate at-player portal on first pose
src = src.replace('state["want_portal"] = "auto"', 'state["want_portal"] = "command"')
# hook the pose branch
old = ('                    want = state.get("want_portal")\n'
       '                    if want:\n'
       '                        state["want_portal"] = None\n'
       '                        send_portal(c, state, pos, at_player=(want == "command"))')
new = old + '\n                    exp_tick(c, state, pos)'
assert old in src
src = src.replace(old, new)
src = src.replace('                    state["pos"] = pos\n',
                  '                    state["pos"] = pos\n'
                  '                    state["motion"] = msg.get("motion") or state.get("motion") or 0\n')
# insert experiment function before the server loop
exp = r'''
def exp_tick(c, state, pos):
    n = state.get("poses", 0) + 1
    state["poses"] = n
    if (state.get("realm") or {}).get("kind") == "hall":
        return
    if n == 5:
        log("  EXPERIMENT A: drawn at player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9001, "tint": [196, 150, 255],
                            "shape": {"kind": "drawn",
                                      "center": [pos[0], pos[1] + 1.0, pos[2]],
                                      "normal": [1, 0, 0], "up": [0, 1, 0],
                                      "width": 9, "rows": [63] + [511] * 15}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9001,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 55:
        log("  EXPERIMENT B: drawn horizontal below player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9002, "tint": [196, 150, 255],
                            "shape": {"kind": "drawn",
                                      "center": [pos[0], pos[1] - 1.0, pos[2]],
                                      "normal": [0, 1, 0], "up": [1, 0, 0],
                                      "width": 9, "rows": [511] * 16}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9002,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 105:
        log("  EXPERIMENT C: stand axis 0 at player")
        send(c, {"type": "portal_opened", "player": state["id"],
                 "portal": {"id": 9003, "tint": [196, 150, 255],
                            "shape": {"kind": "stand",
                                      "stands": [[int(pos[0]), int(pos[1]), int(pos[2])]],
                                      "axis": 0}},
                 "fresh": False})
        send(c, {"type": "portal_lead", "player": state["id"], "id": 9003,
                 "lead": {"realm": {"kind": "hall"}, "open_both": True,
                          "exit_open_both": False}})
    elif n == 155:
        log("  EXPERIMENT D: poses_moving self correction")
        send(c, {"type": "poses_moving",
                 "players": [{"id": state["id"],
                              "position": [pos[0] + 2.0, pos[1], pos[2]],
                              "yaw": 0.0}],
                 "motions": [state.get("motion", 0)]})
    elif n == 205:
        log("  EXPERIMENT DONE")


'''
marker = 'open(LOG, "w").close()'
src = src.replace(marker, exp + marker)
open("_re/server_exp.py", "w", encoding="utf-8").write(src)
print("wrote _re/server_exp.py", len(src))
