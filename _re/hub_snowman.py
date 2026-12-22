"""Server-steered Hub snowman: the deterministic walk (mixed prototype).

The server-side half of the ``hub_snowman`` clientside mod.  One snowman actor
is walked over the standable cells of OUR Hub and every client applies the walk
to its own copy through the chat-notice extension markers

    0x13 S <8 hex id><8 hex x><8 hex y><8 hex z><4 hex yaw>   spawn
    0x14 W <8 hex id><8 hex x><8 hex y><8 hex z>              waypoint
    0x15 R <8 hex id>                                        remove

(signed i32 positions in 1/64 block units; the spawn yaw is a u16 turn
fraction of ``2*pi``).  The client's own snowfolk AI does the turning, the
stepping and the hop animation; the server only paces the next waypoint.
The C# server implements the same algorithm
(``ZnwPbServer.Core/Features/HubSnowman.cs``); the shared xorshift64* stream,
candidate ordering and BFS neighbour order make one seed produce one walk in
both, checked by the golden sequence in ``test_hub_snowman.py``.

This module is pure (no server globals): ``server.py`` owns the loop that
ticks it and sends the markers.
"""
import math
import struct

ACTOR_ID = 0x5E0A0001
FLOOR_Y = 65.0
SPEED = 1.6                     # blocks/s (the client's own wander speed)
TICK = 0.1                      # the loop cadence
PAUSE_INITIAL = 2.0
PAUSE_ARRIVAL = 1.1              # the native "at destination" pause
MIN_TARGET = 2.5
MAX_TARGET = 16.0
TURN_SECONDS = 0.35             # a direction change turns first
CHAIN_MARGIN = 0.25             # send the next waypoint just before arrival
RESEND = 0.8                    # repeat the current waypoint while walking
RESEND_SPAWN = 2.0              # S repeat (the client swallows markers while loading)
PROXIMITY = 3.0                 # blocks: a player this close holds the walk
HOLD_MIN = 2.0
HOLD_MAX = 5.0
WAYPOINT_CELLS = 5
DEFAULT_SEED = 0x5EED5EED5EED5EED
STEPS = ((0, 1), (1, 0), (0, -1), (-1, 0))
# The snowman starts 4 blocks in front of the Hub spawn: after the /hub snap the
# player faces -X (yaw +pi/2), so the cell is spawn.x - 4, spawn.z.
START_OFFSET = (-4.0, 0.0)
MASK64 = 0xFFFFFFFFFFFFFFFF


def round_away(value):
    """Round half away from zero (C# MidpointRounding.AwayFromZero)."""
    return math.floor(value + 0.5) if value >= 0 else math.ceil(value - 0.5)


def message(marker, actor, position=None, yaw=None):
    """One S/W/R steering marker as the error-message text."""
    text = "\u0001" + chr(marker) + "%08x" % (int(actor) & 0xFFFFFFFF)
    if marker in (0x13, 0x14):
        for value in position:
            text += "%08x" % (round_away(value * 64.0) & 0xFFFFFFFF)
        if marker == 0x13:
            text += "%04x" % (round_away(yaw / (2 * math.pi / 65536)) & 0xFFFF)
    return text


def walkable_cells(raw):
    """Standable cells of a Hub snapshot: solid y=64, air y=65 and 66.

    ``raw`` is the decoded ``<HHBH`` cell stream (x u16, z u16, y u8, state
    u16; bit 0x80 of y marks an extended cell with a trailing u16).
    """
    states = {}
    offset = 0
    while offset + 7 <= len(raw):
        x, z, y_raw, state = struct.unpack_from("<HHBH", raw, offset)
        offset += 7
        y = y_raw & 0x7F
        if y_raw & 0x80:
            offset += 2
        if 64 <= y <= 66:
            states[(x, y, z)] = state
    return {(x, z) for (x, y, z), value in states.items()
            if y == 64 and value != 0
            and states.get((x, 65, z), 0) == 0 and states.get((x, 66, z), 0) == 0}


def nearest(walkable, x, z):
    """The standable cell nearest to a point (lexicographic tie-break)."""
    best, best_distance = None, float("inf")
    for cell in walkable:
        dx, dz = cell[0] + 0.5 - x, cell[1] + 0.5 - z
        distance = dx * dx + dz * dz
        if (distance < best_distance
                or (distance == best_distance and best is not None
                    and (cell[0] < best[0]
                         or (cell[0] == best[0] and cell[1] < best[1])))):
            best, best_distance = cell, distance
    return best or (0, 0)


def start_cell(walkable, spawn):
    """The standable cell 4 blocks in front of the Hub spawn (visible on arrival)."""
    return nearest(walkable, spawn[0] + START_OFFSET[0], spawn[2] + START_OFFSET[1])


def reachable(walkable, start):
    """The connected standable component containing ``start``."""
    if start not in walkable:
        return set()
    reached = {start}
    queue = [start]
    while queue:
        x, z = queue.pop(0)
        for dx, dz in STEPS:
            nxt = (x + dx, z + dz)
            if nxt in walkable and nxt not in reached:
                reached.add(nxt)
                queue.append(nxt)
    return reached


class HubSnowmanSim:
    """The deterministic walk: pause -> pick -> BFS path -> waypoints.

    It keeps the walk graph of the first prototype but emits WAYPOINTS: a
    straight run of at most ``WAYPOINT_CELLS`` path cells, the next one only
    after the estimated arrival of the previous one (``turn + length/SPEED``).
    ``players`` (x, z) within ``PROXIMITY`` blocks hold the next waypoint for
    2..5 s - the snowman waits next to a player like the normal AI does.
    """

    def __init__(self, seed=DEFAULT_SEED):
        self.cells = set()
        self.reset(0.5, 0.5)
        self.seed = seed

    def reset(self, x, z):
        self.x, self.z, self.yaw = x, z, 0.0
        self.path = []
        self.index = 0             # the estimate's cell along the path
        self.waypoint_index = 0    # the next path cell to turn into a waypoint
        self.current = None        # the waypoint the client walks to
        self.last_direction = (0.0, 0.0)
        self.due = False           # ``current`` must be sent now
        self.pause_until = PAUSE_INITIAL
        self.next_at = 0.0
        self.resend_at = 0.0
        self.clock = 0.0
        self.holding = False
        self.hold_spent = 0.0
        self.cycles = 0
        self.distance = 0.0

    @property
    def moving(self):
        return self.current is not None

    @property
    def phase(self):
        """"pausing", "walking" or "holding" (a player is close)."""
        return "holding" if self.holding else ("walking" if self.current is not None
                                              else "pausing")

    @property
    def pause(self):
        return max(0.0, self.pause_until - self.clock)

    def configure(self, walkable, start=None):
        start = start or nearest(walkable, 0.0, 0.0)
        self.cells = reachable(walkable, start)
        self.reset(start[0] + 0.5, start[1] + 0.5)
        return bool(self.cells)

    def random(self):
        state = self.seed
        state ^= state >> 12
        state ^= (state << 25) & MASK64
        state ^= state >> 27
        self.seed = state & MASK64
        return (self.seed * 0x2545F4914F6CDD1D) & MASK64

    def tick(self, dt=TICK, players=None):
        if not self.cells or dt <= 0:
            return
        self.clock += dt
        self.update_hold(dt, players)
        if not self.holding:
            self.advance(dt)
        if self.holding:
            return
        if self.current is None:
            if self.clock < self.pause_until:
                return
            if self.waypoint_index >= len(self.path):
                self.pick()
            self.schedule()
            return
        if self.clock >= self.next_at:
            self.schedule()
        elif self.clock >= self.resend_at:
            self.due = True
            self.resend_at = self.clock + RESEND

    def update_hold(self, dt, players):
        near = False
        if players:
            near = any((px - self.x) ** 2 + (pz - self.z) ** 2 <= PROXIMITY ** 2
                       for px, pz in players)
        if near and not self.holding:
            self.holding = True
            self.hold_spent = 0.0
        if not self.holding:
            return
        self.hold_spent += dt
        # Released 2 s after the player leaves, and never held longer than 5 s.
        if self.hold_spent >= HOLD_MAX or (not near and self.hold_spent >= HOLD_MIN):
            self.holding = False
            self.hold_spent = 0.0

    def advance(self, dt):
        remaining = SPEED * dt
        while remaining > 0 and self.index < len(self.path):
            cx, cz = self.path[self.index]
            target_x, target_z = cx + 0.5, cz + 0.5
            dx, dz = target_x - self.x, target_z - self.z
            distance = math.sqrt(dx * dx + dz * dz)
            if distance == 0:
                self.index += 1
                continue
            self.yaw = math.atan2(dx, dz)
            if distance <= remaining:
                self.x, self.z = target_x, target_z
                self.distance += distance
                remaining -= distance
                self.index += 1
            else:
                self.x += dx / distance * remaining
                self.z += dz / distance * remaining
                self.distance += remaining
                remaining = 0

    def take_waypoint(self):
        """The waypoint to send now, or None."""
        if not self.due or self.current is None:
            return None
        self.due = False
        return self.current

    def schedule(self):
        if self.waypoint_index >= len(self.path):
            self.current = None
            self.pause_until = self.clock + PAUSE_ARRIVAL
            return
        start = self.path[self.waypoint_index - 1]
        last = self.path[self.waypoint_index]
        taken = 1
        while taken < WAYPOINT_CELLS and self.waypoint_index + taken < len(self.path):
            nxt = self.path[self.waypoint_index + taken]
            # straight line only: the client AI walks a direct line to it
            straight = ((nxt[0] == start[0] and last[0] == start[0])
                        or (nxt[1] == start[1] and last[1] == start[1]))
            if not straight:
                break
            last = nxt
            taken += 1
        self.waypoint_index += taken
        self.current = last
        self.due = True
        dx, dz = last[0] + 0.5 - self.x, last[1] + 0.5 - self.z
        distance = math.sqrt(dx * dx + dz * dz)
        turn = 0.0
        if distance > 0:
            dot = (self.last_direction[0] * dx + self.last_direction[1] * dz) / distance
            if self.last_direction != (0.0, 0.0) and dot < 0.99:
                turn = TURN_SECONDS
            self.last_direction = (dx / distance, dz / distance)
        self.next_at = self.clock + distance / SPEED + turn - CHAIN_MARGIN
        self.resend_at = self.clock + RESEND

    def pick(self):
        self.cycles += 1
        current = (math.floor(self.x), math.floor(self.z))
        candidates = []
        for cell in self.cells:
            dx = cell[0] + 0.5 - self.x
            dz = cell[1] + 0.5 - self.z
            distance = math.sqrt(dx * dx + dz * dz)
            if MIN_TARGET <= distance <= MAX_TARGET:
                candidates.append(cell)
        candidates.sort()
        if not candidates:
            self.pause_until = self.clock + PAUSE_ARRIVAL
            return
        target = candidates[self.random() % len(candidates)]
        self.path = self.find_path(current, target)
        self.index = 1 if self.path else 0
        self.waypoint_index = self.index
        self.last_direction = (0.0, 0.0)
        if not self.path:
            self.pause_until = self.clock + PAUSE_ARRIVAL

    def find_path(self, start, goal):
        if start == goal:
            return [start]
        if start not in self.cells or goal not in self.cells:
            return []
        parents, seen, queue = {}, {start}, [start]
        while queue:
            current = queue.pop(0)
            if current == goal:
                break
            for dx, dz in STEPS:
                nxt = (current[0] + dx, current[1] + dz)
                if nxt in self.cells and nxt not in seen:
                    seen.add(nxt)
                    parents[nxt] = current
                    queue.append(nxt)
        if goal not in seen:
            return []
        path, node = [], goal
        while node != start:
            path.append(node)
            node = parents[node]
        path.append(start)
        path.reverse()
        return path


def walk_trace(sim, ticks, players=None):
    """(x, z, yaw, phase, waypoint) after each tick - the golden sequence."""
    trace = []
    for _ in range(ticks):
        sim.tick(players=players)
        trace.append((round(sim.x, 6), round(sim.z, 6), round(sim.yaw, 6),
                      sim.phase, sim.take_waypoint()))
    return trace
