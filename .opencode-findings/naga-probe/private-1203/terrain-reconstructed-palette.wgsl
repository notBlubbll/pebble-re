const TRIM_PALETTE = array<vec3<f32>, 13>(vec3<f32>(1.0),vec3<f32>(190.0, 150.0, 253.0) / 255.0,vec3<f32>(238.0, 67.0, 94.0) / 255.0,vec3<f32>(86.0, 153.0, 255.0) / 255.0,vec3<f32>(249.0, 196.0, 56.0) / 255.0,vec3<f32>(242.0, 148.0, 136.0) / 255.0,vec3<f32>(252.0, 208.0, 124.0) / 255.0,vec3<f32>(212.0, 232.0, 129.0) / 255.0,vec3<f32>(122.0, 220.0, 163.0) / 255.0,vec3<f32>(128.0, 222.0, 230.0) / 255.0,vec3<f32>(135.0, 174.0, 250.0) / 255.0,vec3<f32>(179.0, 162.0, 250.0) / 255.0,vec3<f32>(243.0, 168.0, 225.0) / 255.0,);
// Glow texels keep the authored shade ramp and take the selected trim hue.
// A pale glint moves across the band's texels in both the world and the UI.
fn trim_shimmer(c: vec3<f32>, at: vec2<i32>, t: f32, palette: u32) -> vec3<f32> {
    let ramp = max(c.r, max(c.g, c.b)) * (255.0 / 250.0);
    let ink = select(c, TRIM_PALETTE[min(palette, 12u)] * ramp, palette != 0u);
    let breath = 0.84 + 0.16 * sin(t * 2.1);
    let s = f32(at.x - at.y);
    let ph = fract(s / 36.0 - t / 2.4);
    let d = min(ph, 1.0 - ph) * 36.0;
    let glint = clamp(1.0 - d / 3.0, 0.0, 1.0);
    return mix(ink * breath, vec3<f32>(0.86, 0.96, 1.0), glint * glint * 0.85);
}
struct Globals {
    view_proj: mat4x4<f32>,
    inv_view_proj: mat4x4<f32>,
    cam_pos: vec4<f32>,    // xyz, w = seconds
    fog_color: vec4<f32>,  // rgb
    sky_color: vec4<f32>,  // rgb, w = star brightness
    sunrise: vec4<f32>,    // rgba glow
    sun_dir: vec4<f32>,    // xyz towards the sun, w = celestial angle
    fog: vec4<f32>,        // start, end, sky light subtracted (0..11), light mode
    params: vec4<f32>,     // animation frame, AO strength, brightness, fog enabled
    extra: vec4<f32>,      // x = night vision 0..1, y = sky mode, w = lava's layer x 64 + frames
    sky: vec4<f32>,        // x = sky pixel size, yz = screen size, w = focal length (px)
    lights: array<vec4<f32>, 8>,      // glowing things: xyz, w = level at the centre
    light_cols: array<vec4<f32>, 8>,  // their colours
    carried: vec4<f32>,  // light carried about: xyz the box's lowest corner, w 1 when on
    water: vec4<f32>,    // x = how far the camera is under water 0..1
    visual_sky: vec4<f32>, // optional rgb for the visible sky, w = present
    cloud_ink: vec4<f32>, // cloud tint, white with no override
    void_ink: vec4<f32>, // optional rgb for the starry void, w = present
    shake: vec4<f32>,    // the tree being chopped: xyz its foot, w how hard it shakes
    shift: vec4<f32>,    // xyz added to every vertex (the world's meshes in a looping world)
    jelly: vec4<f32>,    // jelly's wobble: xyz where it was hit, w how far pressed in (blocks)
    webs: array<vec4<f32>, 8>,  // contact rustle (webs.rs): xyz the cell corner, positive w for webs, negative for leaves
    fog_density: vec4<f32>, // x = atmospheric fog strength, yz = terrain edge fade start/end
    room_min: vec4<f32>, // w = room cutaway enabled
    room_max: vec4<f32>,
    dungeon_haze: vec4<f32>, // rgb, w = strength along steep view rays
    iso_feet: vec4<f32>,  // player feet, w = cutaway camera active
    iso_toward: vec4<f32>, // direction to camera, w = deck fade enabled
    iso_stone_bridge: vec4<f32>, // boss moat's center and level, w = present
    iso_moat: vec4<f32>, // inner and outer half extents of the moat
    portal_fade: vec4<f32>, // xyz = portal exit, w = enabled
    leaf_fade: vec4<f32>, // leaves the player stands in: xyz centre, w radius (0 = off)
    iso_mask_at: vec4<f32>,
    motion: vec4<f32>, // x = 1 when leaves and plants sway in the wind (Options: Tree Sway) // isometric cutaway window's lowest cell, w = 0 off, else 1 + drawn past it
};

fn outside_room(pos: vec3<f32>) -> bool {
    return g.room_min.w > 0.0 && (any(pos < g.room_min.xyz) || any(pos > g.room_max.xyz));
}
// Shared by inventory and world objects. All shapes snap to item texels.
fn magic_hash(c: vec2<f32>, seed: u32, k: u32) -> f32 {
    var h = u32(i32(c.x) + 4096) * 374761393u + u32(i32(c.y) + 4096) * 668265263u + seed * 2246822519u + k * 3266489917u;
    h = (h ^ (h >> 13u)) * 1274126177u;
    return f32((h ^ (h >> 16u)) & 0xFFFFu) / 65535.0;
}

fn magic_mark(delta: vec2<f32>, age: f32, pulse: f32, pattern: f32, kind: u32) -> f32 {
    let d = abs(delta);
    if (kind == 1u) {
        // A tiny branching snowflake with a clean cyan crystal at its center.
        let arm = floor(pulse * 2.5);
        let axis = min(d.x, d.y) == 0.0 && max(d.x, d.y) <= arm;
        let branch = pulse > 0.68 && d.x == 1.0 && d.y == 1.0;
        return select(0.0, select(0.65, 1.0, d.x + d.y == 0.0), axis || branch);
    }
    if (kind == 2u) {
        // Sudden crooked sparks with a separate short branch at full flash.
        let x = delta.x * select(-1.0, 1.0, pattern >= 0.5);
        let main = (delta.y == -2.0 && x == 1.0)
            || (delta.y == -1.0 && x >= 0.0 && x <= 1.0)
            || (delta.y == 0.0 && x == 0.0)
            || (delta.y == 1.0 && x >= -1.0 && x <= 0.0)
            || (delta.y == 2.0 && x == -1.0);
        let branch = age < 0.45 && delta.y == 0.0 && x == -1.0;
        return select(0.0, select(0.74, 1.0, d.x + d.y == 0.0), main || branch);
    }
    if (kind >= 3u) {
        // (and a soul's, 4 and 5: the same flame in its own colours)
        // A red ember rises one texel at a time, with a gold hot center.
        let ember = delta + vec2<f32>(0.0, floor(age * 2.5));
        let flame = abs(ember.x) == 0.0 && ember.y >= -1.0 && ember.y <= 0.0;
        let skirt = pulse > 0.62 && abs(ember.x) == 1.0 && ember.y == 1.0;
        return select(0.0, select(0.62, 1.0, ember.y == 0.0 && ember.x == 0.0), flame || skirt);
    }
    let arm = floor(pulse * 1.6);
    let cross = (d.x == 0.0 && d.y <= arm) || (d.y == 0.0 && d.x <= arm);
    return select(0.0, select(0.7, 1.0, d.x + d.y == 0.0), cross);
}

fn magic_glimmer(c: vec3<f32>, p: vec2<f32>, t: f32, seed: u32, kind: u32) -> vec3<f32> {
    let texel = floor(p);
    let cell = floor(texel / 5.0);
    var power = 0.0;
    for (var dy = -1; dy <= 1; dy = dy + 1) {
        for (var dx = -1; dx <= 1; dx = dx + 1) {
            let cc = cell + vec2<f32>(f32(dx), f32(dy));
            let pattern = magic_hash(cc, seed, 0u);
            if (pattern < 0.25) {
                continue;
            }
            let at = cc * 5.0 + floor(vec2<f32>(magic_hash(cc, seed, 1u), magic_hash(cc, seed, 2u)) * 5.0);
            let period = 1.7 + magic_hash(cc, seed, 3u) * 1.6;
            var life = 0.4 + magic_hash(cc, seed, 4u) * 0.4;
            if (kind == 1u) { life = life * 1.35; }
            if (kind == 2u) { life = 0.12 + life * 0.25; }
            let age = fract(t / period + magic_hash(cc, seed, 5u)) * period / life;
            if (age >= 1.0) {
                continue;
            }
            let pulse = sin(3.14159 * age);
            let mark = magic_mark(texel - at, age, pulse, pattern, kind);
            power = max(power, min(pulse * 1.7, 1.0) * mark);
        }
    }
    let colors = array<vec3<f32>, 6>(
        vec3<f32>(1.0, 0.95, 1.0),
        mix(vec3<f32>(0.27, 0.7, 0.97), vec3<f32>(0.89, 0.99, 1.0), power),
        mix(vec3<f32>(0.97, 0.65, 0.12), vec3<f32>(1.0, 0.99, 0.7), power),
        mix(vec3<f32>(1.0, 0.22, 0.067), vec3<f32>(1.0, 0.81, 0.26), power),
        // a soul: its deep teal, pale mint at the heart
        mix(vec3<f32>(0.05, 0.6, 0.56), vec3<f32>(0.85, 1.0, 0.96), power),
        // a dark soul: its violet, lilac at the heart
        mix(vec3<f32>(0.34, 0.05, 0.62), vec3<f32>(0.86, 0.62, 1.0), power),
    );
    return mix(c, colors[min(kind, 5u)], clamp(power, 0.0, 1.0));
}
// The void, painted onto a figure (the Pebble Cape's wearer, tier_capes.rs):
// the void's sky as sky.wgsl's void_screen paints it, seen through them as
// through a window. Its sheets of specks slide as the view turns (`turn`:
// how far round and up you look, radians), drift by themselves and shift as
// you walk (`walk`); dim teal and green dust, pale-teal specks with a faint
// tail under them, and blue ones whizzing along their rows. `px` is the
// screen pixel, `unit` how many screen pixels to a speck, `focal` the view's
// focal length (pixels), `t` the clock. (terrain.wgsl and ui.wgsl both.)
// A figure is small against the sky, so its specks are thicker than the
// sky's (sky.wgsl: dust 0.972, bright 0.9989, blue 0.0008), or it would
// read as plain black.
const VOID_SKIN_DUST: f32 = 0.955;
const VOID_SKIN_BRIGHT: f32 = 0.993;
const VOID_SKIN_BLUE: f32 = 0.0015;
// Its specks are this much bigger than `unit`, and drift and whizz at this
// fraction of the pace (the user, Dec 7: "way slower and bigger").
const VOID_SKIN_SCALE: f32 = 2.5;
const VOID_SKIN_PACE: f32 = 0.22;

fn void_skin_hash(p: vec2<f32>) -> f32 {
    var p3 = fract(vec3<f32>(p.x, p.y, p.x) * 0.1031);
    p3 = p3 + dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

fn void_skin_speck(cell: vec2<f32>, kf: f32) -> f32 {
    return void_skin_hash(cell + vec2<f32>(kf * 191.0, kf * 73.0));
}

fn void_skin_specks(px: vec2<f32>, unit_in: f32, focal: f32, t_in: f32, turn: vec2<f32>, walk: vec2<f32>) -> vec3<f32> {
    let tau = 6.2831853;
    let unit = floor(unit_in * VOID_SKIN_SCALE);
    let t = t_in * VOID_SKIN_PACE;
    let grain = void_skin_hash(floor(px / unit) + vec2<f32>(3.0, 7.0));
    var rgb = vec3<f32>(0.008, 0.020, 0.034) * (0.7 + 0.6 * grain);
    for (var k = 5; k >= 0; k = k - 1) {
        let kf = f32(k);
        let size = unit + max(0.0, 2.0 - kf);
        let round_k = max(floor(tau * focal * pow(0.72, kf) / size), 16.0);
        let drift = vec2<f32>(cos(0.5 + kf * 0.35), sin(0.5 + kf * 0.35)) * (7.0 - kf) * 0.55 * t;
        let off = vec2<f32>(-turn.x / tau, -turn.y / tau) * round_k + drift + walk * (0.7 / (1.0 + kf));
        let q = px + floor(off * size);
        var cell = floor(q / size);
        cell.x = cell.x - round_k * floor(cell.x / round_k);
        let near = 1.0 - kf * 0.13;
        let h = void_skin_speck(cell, kf);
        let hh = fract(h * 517.3);
        if (h > VOID_SKIN_DUST) {
            var dc = vec3<f32>(0.04, 0.15, 0.16);
            if (hh > 0.55) { dc = vec3<f32>(0.05, 0.16, 0.10); }
            if (hh > 0.94) { dc = vec3<f32>(0.14, 0.06, 0.10); }
            rgb = max(rgb, dc * near * (0.3 + 0.7 * fract(hh * 7.0)));
        }
        if (h > VOID_SKIN_BRIGHT) {
            rgb = max(rgb, vec3<f32>(0.34, 0.74, 0.76) * near * (0.55 + 0.45 * fract(hh * 9.0)));
        } else if (void_skin_speck(cell + vec2<f32>(0.0, -1.0), kf) > VOID_SKIN_BRIGHT) {
            rgb = max(rgb, vec3<f32>(0.09, 0.27, 0.28) * near);
        }
        let rs = void_skin_hash(vec2<f32>(cell.y, kf * 13.7 + 5.0));
        let way = select(-1.0, 1.0, rs > 0.5);
        let pace = 5.0 * (0.35 + fract(rs * 37.0)) * (1.0 - kf * 0.1);
        let run = t * pace + sin(t * (0.6 + fract(rs * 91.0)) + rs * 40.0) * 1.5;
        let bx = cell.x + way * floor(run);
        let b0 = vec2<f32>(bx - round_k * floor(bx / round_k), cell.y);
        let b1 = vec2<f32>(bx - way - round_k * floor((bx - way) / round_k), cell.y);
        let b2 = vec2<f32>(bx - way * 2.0 - round_k * floor((bx - way * 2.0) / round_k), cell.y);
        if (void_skin_speck(b0, kf) < VOID_SKIN_BLUE) {
            rgb = max(rgb, vec3<f32>(0.10, 0.36, 0.95) * near);
        } else if (void_skin_speck(b1, kf) < VOID_SKIN_BLUE) {
            rgb = max(rgb, vec3<f32>(0.07, 0.24, 0.62) * near);
        } else if (void_skin_speck(b2, kf) < VOID_SKIN_BLUE) {
            rgb = max(rgb, vec3<f32>(0.03, 0.10, 0.26) * near);
        }
    }
    return rgb;
}

// A void figure's face: the void, a touch darker or lighter as the face
// turns from the light (`shade` 0..1), with a faint teal sheen so its
// shape reads against a dark place.
fn void_skin_face(rgb: vec3<f32>, shade: f32) -> vec3<f32> {
    return rgb * (0.75 + 0.5 * shade) + vec3<f32>(0.010, 0.030, 0.036) * shade;
}
// Terrain, entities, particles and the first-person hand all share this shader.
// Lighting is Beta 1.7: a light level per channel (sky, R, G, B), mapped through
// Beta's brightness table, times a fixed shade per face direction and AO.

@group(0) @binding(0) var<uniform> g: Globals;
@group(0) @binding(1) var tiles: texture_2d_array<f32>;
@group(0) @binding(2) var samp: sampler;
@group(0) @binding(3) var atlas: texture_2d<f32>;
// light carried about (a lantern on your back): a box of cells round you,
// rgb the light level x 16, a 1 where the cell is solid (carried.rs)
@group(0) @binding(5) var carried_cells: texture_3d<f32>;
@group(0) @binding(6) var material_atlas: texture_2d<f32>;
// the isometric cutaway's cells (isomask.rs): bit 7 reachable, bits 0-6 opacity
@group(0) @binding(7) var iso_mask: texture_3d<u32>;
// the world as drawn before the crystals, for them to be seen through
// (only fs_crystal's pipeline binds group 1)
@group(1) @binding(0) var behind: texture_2d<f32>;
@group(1) @binding(1) var behind_samp: sampler;

struct VIn {
    @location(0) pos: vec3<f32>,
    @location(1) uv: vec2<f32>,
    @location(2) tex: u32,
    @location(3) light: vec4<u32>,
    @location(4) ao: u32,
};

struct VOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) @interpolate(flat) tex: u32,
    @location(2) @interpolate(flat) light: vec4<u32>,
    @location(3) @interpolate(flat) ao: u32,
    @location(4) wpos: vec3<f32>,
    // the position from the camera: small numbers, so its slope across the
    // screen (a face's normal) comes out clean, not speckled by rounding
    @location(5) rel: vec3<f32>,
    @location(6) liquid_coverage: f32,
    // how bright a leaf's place in its tree's canopy makes it (1: as it is)
    @location(7) leaf_shade: f32,
};

// tex bit 15: the surface of water or lava (its top face and its sides' top
// edge); bit 31: hot (lava, magma stone)
const FLAG_WAVE: u32 = 0x8000u;

fn is_hot(tex: u32) -> bool {
    return (tex >> 31u) != 0u;
}

// A hot face's texels at full alpha (all of lava's, magma stone's cracks;
// its stone texels have alpha 254) glow by themselves.
// Can a face carry the mesher's marks in its light words (MARK_GREEN_ONLY,
// MARK_NEGATIVE, MARK_GLOW)? Not water or lava, whose surfaces and runs
// keep their depth in those bits: not a wave, nor anything with frames.
fn marked(tex: u32) -> bool {
    return (tex & FLAG_WAVE) == 0u && (tex & (1u << 24u)) == 0u;
}

fn hot_texel(tex: u32, c: vec4<f32>) -> bool {
    return is_hot(tex) && c.a > 0.998;
}

// A texel that keeps its own colour wherever its block lies, and shines by
// itself: alpha 254 on a block that isn't hot (mycelium's blue, over stone
// that darkens with the deep). On a hot block 254 is its rock, which the
// deep does darken.
fn own_texel(tex: u32, c: vec4<f32>) -> bool {
    return !is_hot(tex) && c.a > 0.994 && c.a < 0.998;
}

// the light level such a texel never falls below (15 is full light, as the
// mushrooms' glowing caps are drawn): a soft glow, well under the caps'
const OWN_GLOW: f32 = 11.0;

// Root & Ruin's liquid surface: two crossed waves in world space, each term
// one-sided (sin*0.5+0.5), so the surface only lifts above its rest height
// and never opens a gap at a pool's edge. Crests catch the light and troughs
// sit in shade (WAVE_MID centres that, WAVE_SHADE is how hard it bites).
const WAVE_A: f32 = 0.040;
const WAVE_B: f32 = 0.028;
const WAVE_MID: f32 = 0.034;
const WAVE_SHADE: f32 = 3.4;
// lava is thick: its waves roll this much slower than water's
const LAVA_WAVE_SPEED: f32 = 0.45;

fn wave_h(p: vec2<f32>, hot: bool) -> f32 {
    let t = g.cam_pos.w * select(1.0, LAVA_WAVE_SPEED, hot);
    return (sin(p.x * 0.95 + t * 1.30) * 0.5 + 0.5) * WAVE_A + (sin(p.y * 0.71 - t * 0.95) * 0.5 + 0.5) * WAVE_B;
}

// The glow of hot things breathes in and out every BREATH seconds. Their own
// texels shine at HOT_GLOW (up by HOT_PULSE as it breathes in), the brightest
// going towards yellow-white; the light they give lies HEAT_LIFT levels
// above a torch's of the same level, swaying HEAT_SWAY levels either way.
const BREATH: f32 = 3.6;
const HOT_GLOW: f32 = 1.15;
const HOT_PULSE: f32 = 0.22;
const HOT_WHITE: f32 = 0.35;
const HEAT_LIFT: f32 = 2.0;
const HEAT_SWAY: f32 = 1.0;

fn breathing() -> f32 {
    return 0.5 - 0.5 * cos(g.cam_pos.w * 6.2831853 / BREATH);
}

// A tree being chopped: what lies within SHAKE_REACH blocks of its trunk
// shakes, SHAKE_LEAN more for each block up it, the leaves SHAKE_LEAVES as
// much again each their own way.
const SHAKE_REACH: f32 = 7.5;
const SHAKE_LEAN: f32 = 0.16;
const SHAKE_LEAVES: f32 = 0.9;

// How far a tree's leaves sway in the wind (blocks).
// (the user, Dec 3: "make them feel more pixelated": the sway moves in
// whole pixels of a block, LEAF_PX, and in steps of time, LEAF_STEPS a
// second, so leaves hop a pixel at a time rather than glide; LEAF_SWAY is
// big enough that the hop is a pixel either way of rest, now and then.
// Dec 4, "can we make the leaves waviness more subtle?": about half what
// it was, so a leaf sits still or one pixel off; a slow gust, LEAF_GUST,
// now and then pushes it to two)
const LEAF_SWAY: f32 = 0.024;
const LEAF_GUST: f32 = 2.2;
// A reed (the mesher's REED_MARK): the leaves' sway, but far slower and
// rolling along its stalk gently (Dec 7, the user: "make the reed
// wobbliness wayyy slower"): REED_PACE of the leaves' pace, its phase
// changing REED_SPREAD as fast along the stalk.
const REED_MARK: u32 = 19u;
const REED_PACE: f32 = 0.16;
const REED_SPREAD: f32 = 0.3;

// Jelly's wobble (vs): how far round where it was hit it moves (blocks),
// how deep (from its top down), how much it bulges out for how far it is
// pressed in, how many steps a second its shiver takes, and how big that
// shiver is (in pixels, 0 still).
const JELLY_REACH: f32 = 3.5;
const JELLY_DEPTH: f32 = 2.5;
const JELLY_BULGE: f32 = 0.45;
const JELLY_STEPS: f32 = 3.0;
const JELLY_IDLE: f32 = 1.0;
const LEAF_PX: f32 = 16.0;
const LEAF_STEPS: f32 = 6.0;

// The darker rim round a tree's leaves (fs_cutout): its texels are drawn
// this much of their own colour. THE SWITCH: 1.0 turns the outline off.
const LEAF_OUTLINE: f32 = 1.0;

// The sea's plants: how far kelp sways (blocks for each block up its strand,
// as far as SEA_KELP_FULL blocks up), seagrass at its tips, a coral fan or a
// coral's tuft rocks at its top; how far an anemone's tentacles lean out as
// it breathes, and an urchin's spines twitch. All slow and small: a current,
// not a storm. (Dec 4, "make kelp and underwater plants wavy like how trees
// are": they move as the leaves do, in whole pixels, LEAF_PX, and steps of
// time, LEAF_STEPS, so they hop a pixel at a time; what stands on the floor
// stays put. And "make coral blocks and bushy part wavy too but just not as
// wavy": a coral's trunks, arms and bushy tips, CORAL_MARK, rock together
// SEA_CORAL_SWAY, about a third of a tall kelp's top.)
const SEA_KELP_SWAY: f32 = 0.042;
const SEA_KELP_FULL: f32 = 5.0;
const SEA_GRASS_SWAY: f32 = 0.075;
const SEA_FAN_ROCK: f32 = 0.07;
const SEA_TUFT_ROCK: f32 = 0.04;
const SEA_PULSE_OUT: f32 = 0.16;
const SEA_TWITCH: f32 = 0.035;
const SEA_CORAL_SWAY: f32 = 0.07;
const CORAL_MARK: u32 = 16u;

// `high`: how high the corner is over the plant's foot (blocks; a kelp's,
// over the foot of its whole strand). The sway runs up a kelp strand as a
// slow wave, the more the higher, each strand by its own column.
fn sea_move(p: vec3<f32>, how: u32, high: f32) -> vec3<f32> {
    let raw_t = g.cam_pos.w;
    let t = floor(raw_t * LEAF_STEPS) / LEAF_STEPS;
    // (each plant a little out of step with its neighbours)
    var ph = p.x * 0.37 + p.z * 0.29 + sin(p.x * 1.7 - p.z * 1.3) * 0.6;
    var q = p;
    if (how == 1u) {
        // (a strand all as one: its column's)
        let c = floor(p.xz) + vec2<f32>(0.5);
        ph = c.x * 0.37 + c.y * 0.29 + sin(c.x * 1.7 - c.y * 1.3) * 0.6;
        let w = t * 0.9 + ph - p.y * 0.3;
        let a = SEA_KELP_SWAY * min(high, SEA_KELP_FULL);
        q.x = q.x + sin(w) * a;
        q.z = q.z + sin(w * 0.77 + 1.9) * a * 0.6;
    } else if (how == 2u) {
        let w = t * 1.3 + ph - p.y * 0.35;
        let a = SEA_GRASS_SWAY * high * high;
        q.x = q.x + sin(w) * a;
        q.z = q.z + sin(w * 0.77 + 1.9) * a * 0.6;
    } else if (how == 4u || how == 6u) {
        let a = select(SEA_FAN_ROCK, SEA_TUFT_ROCK, how == 6u) * high;
        q.x = q.x + sin(t * 0.8 + ph) * a;
        q.z = q.z + sin(t * 0.6 + ph * 1.3 + 1.1) * a * 0.5;
    } else if (how == 3u || how == 5u) {
        // out from the middle of its cell (an anemone, an urchin stand there)
        let d = p.xz - (floor(p.xz) + vec2<f32>(0.5));
        var k: f32;
        if (how == 3u) {
            k = SEA_PULSE_OUT * high * (0.5 + 0.5 * sin(t * 1.2 + ph * 3.0));
        } else {
            // now and then a quick shiver, each urchin at its own time (a
            // twitch, not a sway: smooth, as it was)
            let now = pow(max(sin(raw_t * 0.45 + ph * 5.0), 0.0), 40.0);
            k = SEA_TWITCH * high * now * sin(raw_t * 37.0 + ph * 11.0);
            return vec3<f32>(q.x + d.x * k, q.y + high * k * 0.15, q.z + d.y * k);
        }
        q = vec3<f32>(q.x + d.x * k, q.y + high * k * 0.15, q.z + d.y * k);
    }
    // (in whole pixels of a block, as the leaves)
    return p + round((q - p) * LEAF_PX) / LEAF_PX;
}

// A tall flower in the wind (the user, Dec 5: "have two block tall flowers
// do the wavy animation leaves get"): the leaves' sway and gusts, in their
// whole pixels and steps of time, the more the higher over its foot
// (`high`, blocks), not at all at the ground. Its phase is by where it
// stands, slowly, so its two halves and its corners go together and a
// field of them sways in a wave. (Then: "make all plants sway, including
// grass, small flowers, etc but only on the surface": every plant out
// under the sky, the same way, mesher's `sways`.)
const FLOWER_SWAY: f32 = 0.045;
fn flower_sway(p: vec3<f32>, high: f32) -> vec3<f32> {
    let off = flower_sway_off(p, high);
    return vec3<f32>(p.x + off.x, p.y, p.z + off.y);
}
// (how far along x and z, by where `p` is)
fn flower_sway_off(p: vec3<f32>, high: f32) -> vec2<f32> {
    let t = floor(g.cam_pos.w * LEAF_STEPS) / LEAF_STEPS;
    let a1 = t * 1.3 + p.x * 0.23 + p.z * 0.17;
    let a2 = t * 2.6 + p.z * 0.37 - p.x * 0.29;
    let gust = pow(max(sin(t * 0.21 + p.x * 0.05 + p.z * 0.04), 0.0), 8.0);
    let a = FLOWER_SWAY * high * (1.0 + LEAF_GUST * gust);
    let off = vec2<f32>(sin(a1) + sin(a2) * 0.4, cos(a1 * 0.9 + 0.7) + cos(a2) * 0.4) * a;
    return round(off * LEAF_PX) / LEAF_PX;
}

// A coral's trunks, arms and bushy tips rock a little in the current, all
// of one coral together (its parts lie close), in whole pixels.
fn coral_move(p: vec3<f32>) -> vec3<f32> {
    let t = floor(g.cam_pos.w * LEAF_STEPS) / LEAF_STEPS;
    let ph = p.x * 0.21 + p.z * 0.17 + p.y * 0.12;
    let off = vec2<f32>(sin(t * 0.8 + ph), sin(t * 0.6 + ph * 1.3 + 1.1) * 0.6) * SEA_CORAL_SWAY;
    return vec3<f32>(p.x + round(off.x * LEAF_PX) / LEAF_PX, p.y, p.z + round(off.y * LEAF_PX) / LEAF_PX);
}

// A cobweb (the mesher's SEA_WEB) is still till something goes through it;
// then it shakes as a tree's leaves do, in whole pixels (LEAF_PX) and steps
// of time (WEB_STEPS a second, quicker than the leaves' wind), each corner
// its own way, the web's middle the most (`free`, 0 at its rim to 1) and
// its rim WEB_RIM as much, easing still as the game's `w` for it falls.
// WEB_SHAKE: how far its middle goes at most (blocks).
const WEB_SHAKE: f32 = 0.1;
const WEB_RIM: f32 = 0.3;
const WEB_STEPS: f32 = 10.0;

// `cell`: where the corner sits in the world as meshed (no looping shift).
fn web_move(cell: vec3<f32>, p: vec3<f32>, free: f32, leaf: bool) -> vec3<f32> {
    var w = 0.0;
    for (var i = 0u; i < 8u; i = i + 1u) {
        let c = g.webs[i];
        let d = abs(cell - c.xyz - vec3<f32>(0.5));
        let distance = max(d.x, max(d.y, d.z));
        // Leaf sprigs extend beyond the block and soften at their tips.
        if (leaf && c.w < 0.0 && distance < 1.7) {
            w = max(w, -c.w * (1.0 - smoothstep(0.65, 1.7, distance)));
        } else if (!leaf && c.w > 0.0 && distance <= 0.52) {
            w = max(w, c.w);
        }
    }
    if (w <= 0.0) {
        return p;
    }
    let t = floor(g.cam_pos.w * WEB_STEPS) / WEB_STEPS;
    let a1 = t * 9.0 + cell.x * 2.9 + cell.z * 2.3 + cell.y * 3.1;
    let a2 = t * 13.0 + cell.z * 4.1 - cell.x * 2.7 + cell.y * 1.9;
    let amp = WEB_SHAKE * w * (WEB_RIM + (1.0 - WEB_RIM) * free);
    let off = vec3<f32>(sin(a1) + sin(a2) * 0.5, sin(a2 + 1.1) * 0.6, cos(a1 * 0.9 + 0.7) + cos(a2) * 0.5) * amp;
    return p + round(off * LEAF_PX) / LEAF_PX;
}

@vertex
fn vs(v: VIn) -> VOut {
    var o: VOut;
    var pos = v.pos + g.shift.xyz;
    let si = (v.tex >> 16u) & 7u;
    let cloud_block = v.uv.y >= 64.0 && v.uv.y <= 65.0 && (v.tex & 0x100000u) == 0u;
    // Water and lava share each corner's wave lift across every touching
    // face, including where level water meets a slope. Atlas models such
    // as lily pads use their regular wave flag.
    var uv = v.uv;
    var wave = 0.0;
    var coverage = 1.0;
    let liquid_vertex = uv.y >= 128.0 && uv.y < 288.0 && (v.tex & 0x100000u) == 0u;
    if (liquid_vertex) {
        let data = u32(floor((uv.y - 128.0) / 4.0));
        uv.y = uv.y - 128.0 - f32(data) * 4.0;
        wave = f32(data >> 3u) / 4.0;
        coverage = f32(data & 7u) / 5.0;
    } else if (si != 7u && (v.tex & FLAG_WAVE) != 0u && (si == 3u || (si != 2u && uv.y < 0.5) || (v.tex & 0x100000u) != 0u)) {
        wave = 1.0 - still_of(uv.x);
    }
    if (wave > 0.0) {
        pos.y = pos.y + wave_h(v.pos.xz, is_hot(v.tex)) * wave;
    }
    // the tree being chopped shakes, its top the most, and its leaves
    // shiver each their own way besides (the mesher marks a tree's logs 2
    // and leaves 3 in ao's top byte, and the blocks of the one tree being
    // chopped 16 besides, so no tree beside it shakes; things drawn off the
    // atlas aren't blocks)
    let mark = v.ao >> 24u;
    // Liquid depth and tint occupy the same fields as these meshes' motion
    // marks. Never let water corners pick up plant, tree or jelly motion.
    let motion_marks = !liquid_vertex && marked(v.tex);
    // (a log of a book world's own wood wears its pigment in palette 0, and
    // a leaf of one its leaf colour in the bits above the land's)
    let shakes = ((mark & 2u) != 0u && ((mark & 128u) == 0u || (mark & 12u) == 0u)) || ((mark & 3u) == 0u && (mark & 0xECu) != 0u);
    if (motion_marks && g.shake.w > 0.0 && si != 7u && (mark & 16u) != 0u && shakes && (v.tex & 0x100000u) == 0u) {
        let d = pos.xz - g.shake.xz;
        let h = pos.y - g.shake.y;
        if (h > -0.6 && dot(d, d) < SHAKE_REACH * SHAKE_REACH) {
            let t = g.cam_pos.w;
            let amp = g.shake.w * (0.3 + max(h, 0.0) * SHAKE_LEAN);
            var off = vec2<f32>(sin(t * 34.0), cos(t * 29.0 + 1.3)) * amp;
            if ((mark & 3u) == 3u) {
                off = off + vec2<f32>(sin(t * 47.0 + pos.x * 5.1 + pos.y * 3.3), sin(t * 41.0 + pos.z * 4.7 + pos.y * 2.9)) * amp * SHAKE_LEAVES;
                pos.y = pos.y + sin(t * 44.0 + pos.x * 3.9 + pos.z * 4.3) * amp * SHAKE_LEAVES * 0.5;
            }
            pos = vec3<f32>(pos.x + off.x, pos.y, pos.z + off.y);
        }
    }
    // the sea's plants move in the water (mesher's sea_model): drawn off the
    // atlas, how they move in tex bits 5..7 and how high the corner is over
    // the plant's foot in bits 8..14 (64ths of a block); bits 0..4 clear
    let sea = (v.tex >> 5u) & 7u;
    if (si != 7u && sea != 0u && sea != 7u && (v.tex & 0x100000u) != 0u && (v.tex & 31u) == 0u) {
        pos = sea_move(pos, sea, f32((v.tex >> 8u) & 127u) / select(64.0, 16.0, sea == 1u));
    }
    if (si != 7u && sea == 7u && (v.tex & 0x100000u) != 0u && (v.tex & 31u) == 0u) {
        pos = web_move(v.pos, pos, f32((v.tex >> 8u) & 127u) / 127.0, false);
    }
    if (motion_marks && si != 7u && mark == CORAL_MARK && (v.tex & 0x100000u) == 0u) {
        pos = coral_move(pos);
    }
    // a plant out under the sky sways as the leaves do (mesher's MARK_SWAY,
    // in the third corner's word and not the first's, where the bit is
    // MARK_NEGATIVE): how high over its foot in the sea's bits for a model
    // off the atlas; for crossed planes (grass, saplings, crops) by its
    // picture's v, 1 at its foot, so the foot stays put
    if (g.motion.x > 0.0 && motion_marks && !cloud_block && si != 7u && (v.light.z & 0x20000u) != 0u && (v.light.x & 0x20000u) == 0u) {
        let high = select(1.0 - uv.y, f32((v.tex >> 8u) & 127u) / 32.0, (v.tex & 0x100000u) != 0u);
        // (a pack flower, mesher's plant_code: by the middle of its own
        // cell, so all its corners move alike and none of its faces
        // drifts a pixel from the others and crosses them)
        var by = pos;
        if ((v.tex & 0x100000u) != 0u && (v.tex & 7u) != 0u) {
            let d = vec2<f32>(f32(v.tex & 7u), f32((v.tex >> 3u) & 7u)) - 2.5;
            by = vec3<f32>(floor(v.pos.x) + d.x + g.shift.x, pos.y, floor(v.pos.z) + d.y + g.shift.z);
        }
        let off = flower_sway_off(by, high);
        pos = vec3<f32>(pos.x + off.x, pos.y, pos.z + off.y);
    }
    // Leaves, waving blocks and clouds share wind across their corners.
    let wavy_surface = (v.light.z & 0x1000000u) != 0u && ((v.light.w | v.light.y) & 0x1000000u) == 0u;
    if (cloud_block || (g.motion.x > 0.0 && motion_marks && si != 7u && ((mark & 3u) == 3u || wavy_surface) && (v.tex & 0x100000u) == 0u)) {
        let reed = motion_marks && mark == REED_MARK;
        let t = floor(g.cam_pos.w * LEAF_STEPS) / LEAF_STEPS * select(1.0, REED_PACE, reed);
        let k = select(1.0, REED_SPREAD, reed);
        let a1 = t * 1.3 + (pos.x * 0.9 + pos.z * 0.6 + pos.y * 0.5) * k;
        let a2 = t * 2.6 + (pos.z * 2.1 - pos.x * 1.3 + pos.y * 1.7) * k;
        // (a gust: slow, rolling across the trees, strong only now and then)
        let gust = pow(max(sin(t * 0.21 + pos.x * 0.05 + pos.z * 0.04), 0.0), 8.0);
        let sway = LEAF_SWAY * (1.0 + LEAF_GUST * gust);
        let off = vec3<f32>(sin(a1) * sway + sin(a2) * sway * 0.4, sin(a2 + 1.1) * sway * 0.4, cos(a1 * 0.9 + 0.7) * sway + cos(a2) * sway * 0.4);
        // (a corner two leaf blocks share moves alike in both, so none parts)
        pos = pos + round(off * LEAF_PX) / LEAF_PX;
    }
    // The mesher sets this flag on leaf blocks and their sprigs.
    if (g.webs[0].w < 0.0 && motion_marks && si != 7u && (v.tex & 0x100000u) == 0u
        && (v.light.z & 0x2000000u) != 0u && (v.light.x & 0x2000000u) == 0u) {
        pos = web_move(v.pos, pos, 1.0, true);
    }
    // jelly (the mesher's JELLY_MARK, 144) wobbles: pressed in where it was
    // hit and bulging out round it, then swinging back past and settling
    // (Game::jelly_wobble); and all of it shivers a pixel now and then. All
    // in whole pixels of a block, as the slimes' jiggle and the leaves'
    // sway go, so it jumps a pixel at a time
    if (motion_marks && si != 7u && mark == 144u && (v.tex & 0x100000u) == 0u) {
        let t = floor(g.cam_pos.w * JELLY_STEPS) / JELLY_STEPS;
        var off = vec3<f32>(0.0, round(sin(t * 1.7 + pos.x * 1.9 + pos.z * 2.7) * 0.8) / 16.0 * JELLY_IDLE, 0.0);
        let d = pos.xz - g.jelly.xz;
        let r = length(d);
        let near = clamp(1.0 - r / JELLY_REACH, 0.0, 1.0) * clamp(1.0 - (g.jelly.y - pos.y) / JELLY_DEPTH, 0.0, 1.0);
        let w = g.jelly.w * near * near;
        off.y = off.y - w;
        if (r > 0.01) {
            off = off + vec3<f32>(d.x, 0.0, d.y) / r * w * JELLY_BULGE;
        }
        pos = pos + round(off * 16.0) / 16.0;
    }
    o.clip = g.view_proj * vec4<f32>(pos, 1.0);
    o.uv = uv;
    o.tex = v.tex;
    // A tree's leaves are darker at the foot of its canopy and brighter
    // toward its top: each corner's share rides in the frame count's bits
    // (mesher's LEAF_SHADE_SHIFT, leaf_canopy::code), which the leaves'
    // faces are rid of here, so nothing after takes them for anything else.
    o.leaf_shade = 1.0;
    if (motion_marks && si != 7u && (mark & 3u) == 3u && (v.tex & 0x100000u) == 0u) {
        let lc = (v.tex >> 25u) & 63u;
        if (lc != 0u) {
            o.leaf_shade = 0.5 + f32(lc) / 80.0;
        }
        o.tex = v.tex & 0x81FFFFFFu;
    }
    o.light = v.light;
    o.ao = v.ao;
    o.wpos = pos;
    o.rel = pos - g.cam_pos.xyz;
    o.liquid_coverage = coverage;
    return o;
}

// Beta's lightBrightnessTable, continuous: level 0..15 -> 0.05..1.0
// The brightness setting (g.params.z: 0.8 Moody to 1.4 Bright, 1 as made).
// Turned up it lifts the dark end of the light, as Minecraft's does, and
// leaves full daylight as it is, so a sunny beach never washes out; turned
// down it dims everything a little, for a moodier look.
const LIFT_MOST: f32 = 0.6;
fn brighten(b: vec3<f32>, k: f32) -> vec3<f32> {
    if (k >= 1.0) {
        let c = clamp(b, vec3<f32>(0.0), vec3<f32>(1.0));
        let lifted = vec3<f32>(1.0) - (vec3<f32>(1.0) - c) * (vec3<f32>(1.0) - c) * (vec3<f32>(1.0) - c);
        return mix(c, lifted, clamp((k - 1.0) / 0.4, 0.0, 1.0) * LIFT_MOST);
    }
    return b * k;
}

fn curve(l: vec3<f32>) -> vec3<f32> {
    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;
    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;
}

fn edge_fog_amount(p: vec3<f32>) -> f32 {
    let edge_start = g.fog_density.y;
    let edge_end = g.fog_density.z;
    // Terrain is culled horizontally. A steep view should fade at the same
    // chunk boundary as a level view, not make nearby cliffs disappear.
    let rel = p - g.cam_pos.xyz;
    let portal_rel = p - g.portal_fade.xyz;
    let distance_sq = select(dot(rel.xz, rel.xz), dot(portal_rel, portal_rel), g.portal_fade.w > 0.0);
    if (edge_end > 0.0 && distance_sq > edge_start * edge_start) {
        return smoothstep(edge_start, edge_end, sqrt(distance_sq));
    }
    return 0.0;
}

fn fog_amount(p: vec3<f32>) -> f32 {
    let rel = p - g.cam_pos.xyz;
    let d = length(rel);
    let atmosphere = clamp((d - g.fog.x) / max(g.fog.y - g.fog.x, 0.001), 0.0, 1.0) * g.fog_density.x;
    return max(atmosphere, edge_fog_amount(p));
}

// Let the actual sky show through at the end of the fade, including its
// darker bands below the horizon. Keep the mask on whole screen pixels.
fn outside_fog_edge(in: VOut) -> bool {
    let edge = edge_fog_amount(in.wpos);
    return edge > 0.65 && smoothstep(0.65, 1.0, edge) > bayer4(vec2<i32>(in.clip.xy));
}

// At dawn and dusk, distance fog takes the sky horizon's warm colour under
// the sun and its dusky violet on the other side. Keep in sync with sky.wgsl.
fn horizon_tint(dir: vec3<f32>, base: vec3<f32>) -> vec3<f32> {
    let a = g.sunrise.a;
    let l = length(dir.xz);
    if (a <= 0.001 || l < 0.0001) {
        return base;
    }
    let side = select(-1.0, 1.0, g.sun_dir.x > 0.0);
    let k = max(dir.x / l * side, 0.0);
    let day = clamp(g.sky_color.b, 0.0, 1.0);
    var c = mix(base, vec3<f32>(0.50, 0.38, 0.60) * (0.45 + 0.55 * day), a * 0.35);
    let warm = mix(g.sunrise.rgb, vec3<f32>(1.0, 0.62, 0.42), 0.35);
    c = mix(c, warm, a * k * k * 0.85);
    return c;
}

fn fog_col(p: vec3<f32>) -> vec3<f32> {
    return horizon_tint(normalize(p - g.cam_pos.xyz), g.fog_color.rgb);
}

// In a keep the dark haze builds up vertically. Long, level views down a
// hall get no extra fog, even when the camera is pitched toward the floor.
fn distance_fog(rgb: vec3<f32>, p: vec3<f32>) -> vec3<f32> {
    let base = mix(rgb, fog_col(p), fog_amount(p));
    if (g.dungeon_haze.w <= 0.0) {
        return base;
    }
    let rel = p - g.cam_pos.xyz;
    let dy = abs(rel.y);
    let slope = dy / max(length(rel), 0.001);
    let haze = smoothstep(0.38, 0.91, slope) * smoothstep(2.2, 10.0, dy);
    return mix(base, g.dungeon_haze.rgb, haze * g.dungeon_haze.w);
}

fn face_shade(i: u32) -> f32 {
    switch i {
        case 0u, 1u: { return 0.6; }   // west / east
        case 2u: { return 0.5; }       // bottom
        case 3u: { return 1.0; }       // top
        case 4u, 5u: { return 0.8; }   // north / south
        default: { return 1.0; }
    }
}

// Fixed fill light gives opposing solid faces a little separation even
// under a uniform light level. Top faces keep their full daylight.
fn terrain_face_contrast(i: u32) -> f32 {
    return array<f32, 6>(0.91, 0.98, 0.92, 1.0, 0.90, 0.98)[i];
}

fn ao_value(level: u32) -> f32 {
    let s = g.params.y;
    // Beta smooth lighting darkens a corner by about a fifth per occluder
    let v = array<f32, 4>(0.45, 0.63, 0.81, 1.0);
    return mix(1.0, v[level & 3u], s);
}

fn corner_ao(packed: u32, t: vec2<f32>) -> f32 {
    let top = mix(ao_value(packed), ao_value(packed >> 2u), t.x);
    let bottom = mix(ao_value(packed >> 4u), ao_value(packed >> 6u), t.x);
    return mix(top, bottom, t.y);
}

// A short pixel-stepped shadow at full-block contacts on solid terrain.
// The mask shares animation-count bits on faces that have no animation.
fn terrain_contact(in: VOut, cells: f32, sky: f32, local_light: f32) -> f32 {
    // Frame counts and atlas/model data also use these bits.
    if ((in.tex & 0x21108000u) != 0x20000000u || ((in.tex >> 16u) & 7u) >= 6u) {
        return 1.0;
    }
    let pixels = clamp(cells, 8.0, 16.0);
    let uv = (floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999)) * pixels) + 0.5) / pixels;
    let mask = (in.tex >> 25u) & 15u;
    let touching = (vec4<u32>(mask) & vec4<u32>(1u, 2u, 4u, 8u)) != vec4<u32>(0u);
    let edges = vec4<f32>(uv.y, 1.0 - uv.y, uv.x, 1.0 - uv.x);
    let nearest = select(vec4<f32>(1.0), edges, touching);
    let distance_to_edge = min(min(nearest.x, nearest.y), min(nearest.z, nearest.w));
    let strength = mix(0.19, 0.28, clamp(sky / 15.0, 0.0, 1.0)) * (1.0 - 0.32 * local_light);
    return 1.0 - g.params.y * strength * (1.0 - smoothstep(0.0, 0.35, distance_to_edge));
}

fn levels(w: u32) -> vec4<f32> {
    // (the low two bits of the sky and red bytes carry the heat)
    // (and, on a water surface, those of the green and blue the water's depth)
    return unpack4x8unorm(w & 0xFCFCFCFCu) * (255.0 / 16.0);
}

// A corner's heat (0..15): the light hot blocks alone give it.
fn heat_of(w: u32) -> f32 {
    return f32((w & 3u) | ((w >> 6u) & 12u));
}

fn material_texel(layer: u32, uv: vec2<f32>) -> vec4<f32> {
    let tile = layer - 2048u;
    let origin = vec2<u32>(tile % 128u, tile / 128u) * 16u;
    let within = vec2<u32>(clamp(uv * 16.0, vec2<f32>(0.0), vec2<f32>(15.999)));
    return textureLoad(material_atlas, vec2<i32>(origin + within), 0);
}

fn has_item_finish(in: VOut) -> bool {
    return ((in.tex >> 16u) & 7u) == 7u && (in.light.w & 0x1000000u) != 0u;
}

// Item masks occupy the bottom bit of the red byte. Read the nearest
// authored texel because lighting and pigment change the sampled colour.
fn item_metal_texel(in: VOut) -> bool {
    if ((in.tex & (1u << 20u)) != 0u) {
        let size = vec2<i32>(textureDimensions(atlas));
        let at = clamp(vec2<i32>(floor(in.uv * vec2<f32>(size))), vec2<i32>(0), size - vec2<i32>(1));
        return abs(textureLoad(atlas, at, 0).a - 253.0 / 255.0) < 0.002;
    }
    let layer = in.tex & 0x7FFFu;
    var exact: vec4<f32>;
    if (layer >= 2048u) {
        exact = material_texel(layer, in.uv);
    } else {
        let size = vec2<i32>(textureDimensions(tiles));
        let at = clamp(vec2<i32>(floor(in.uv * vec2<f32>(size))), vec2<i32>(0), size - vec2<i32>(1));
        exact = textureLoad(tiles, at, i32(layer), 0);
    }
    return (u32(round(exact.r * 255.0)) & 1u) != 0u;
}

fn has_armor_pigment(in: VOut) -> bool {
    let mode = in.ao & 255u;
    return ((in.tex >> 16u) & 7u) == 7u && (mode == 0xC0u || mode == 0xC1u);
}

fn shade(in: VOut) -> vec4<f32> {
    let layer = in.tex & 0x7FFFu;
    let flags = in.tex >> 19u;
    var col: vec4<f32>;
    if ((flags & 2u) != 0u) {
        col = textureSampleLevel(atlas, samp, in.uv, 0.0);
    } else if (layer >= 2048u) {
        col = material_texel(layer, in.uv);
    } else {
        var l = i32(layer);
        if ((flags & 1u) != 0u) {
            l = l + i32(g.params.x);
        }
        if ((flags & 32u) != 0u) {
            // its own number of frames (bits 25..30), a frame every 90 ms:
            // water and lava, as Root & Ruin played them
            let n = max((in.tex >> 25u) & 63u, 1u);
            l = l + i32(u32(g.cam_pos.w * (1000.0 / 90.0)) % n);
        }
        col = textureSampleLevel(tiles, samp, in.uv, l, 0.0);
        // magma stone (hot, not lava itself): its lava flows. Not a hot
        // thing drawn as entities are (a lava bubble): it has its own skin.
        // Nor a hot face without frames (a jack o'lantern's lit face, which
        // only glows as the cracks do: no lava runs in it)
        let code = u32(g.extra.w);
        let lava0 = code >> 6u;
        let own = ((in.tex >> 16u) & 7u) == 7u;
        if (is_hot(in.tex) && !own && (flags & 32u) != 0u && (layer < lava0 || layer >= lava0 + max(code & 63u, 1u))) {
            col = magma_flow(in, col);
        }
    }
    let si = (in.tex >> 16u) & 7u;
    let code = in.ao >> 24u;
    if (si != 7u && code != 0u) {
        // the deep darkens magma stone's stone, not the lava in its cracks,
        // and mycelium's stone, not its blue
        // (the keep's dark bricks' own texels take its colour all the same:
        // mesher's MARK_LIFT_DARK, round 9b)
        var keep = hot_texel(in.tex, col) || (own_texel(in.tex, col) && (in.light.w & 0x20000u) == 0u);
        // (grass of a material: its pigment on its green alone, not its dirt: mesher's MARK_GREEN_ONLY)
        if ((in.light.x & 0x10000u) != 0u && marked(in.tex) && !(col.g > col.r * 1.04 && col.g > col.b * 1.04)) {
            keep = true;
        }
        // (a book world's own plant: its pigment on its blooms, not its green: mesher's MARK_PETALS)
        // (a book world's sapling, MARK_PETALS in its first corner's word
        // alone: its stem, `STEM_ALPHA`, its wood's pigment as the tree's
        // logs; the rest the colour its tree's leaves take: `woods`)
        if ((in.light.x & 0x2000000u) != 0u && (in.light.w & 0x2000000u) == 0u && marked(in.tex)) {
            if (!keep && abs(col.a - STEM_ALPHA) >= 0.002) {
                let leaf = leaf_of(((code >> 2u) & 3u) | ((code >> 3u) & 28u));
                if (leaf != 0u) {
                    col = in_pigment(col, leaf_pigment(leaf));
                }
                keep = true;
            }
        } else if ((in.light.x & 0x2000000u) != 0u && marked(in.tex) && col.g > col.r * 1.04 && col.g > col.b * 1.04) {
            keep = true;
        }
        // (the keep's near-black bricks at home, lifted first so their
        // green reads: mesher's MARK_LIFT, in the fourth corner's word)
        // (never on water, animated and not hot: on its surface that bit is
        // the water's depth, `water_fog`, and the marsh's tinted water was
        // lifted to a glaring cyan wherever a corner's depth was odd)
        let wet = (flags & 32u) != 0u && !is_hot(in.tex);
        if (!keep && !wet && (in.light.w & 0x10000u) != 0u) {
            col = vec4<f32>(min(col.rgb * KEEP_LIFT + vec3<f32>(0.03), vec3<f32>(1.0)), col.a);
        }
        // (the keep's dark bricks, lifted less: its colour, darker; mesher's
        // MARK_LIFT_DARK, round 9b)
        if (!keep && !wet && (in.light.w & 0x20000u) != 0u) {
            col = vec4<f32>(min(col.rgb * KEEP_LIFT_DARK + vec3<f32>(0.015), vec3<f32>(1.0)), col.a);
        }
        // (a pack flower: its stem texels alone take the land's green,
        // more saturated than the grass's: mesher's MARK_STEM, bogflowers.rs)
        if ((in.light.z & 0x10000u) != 0u && marked(in.tex)) {
            if (!keep && abs(col.a - STEM_ALPHA) < 0.002) {
                col = stem_green(col, code);
            }
            keep = true;
        }
        col = select(tinted(col, code), col, keep);
    }
    // the one coral (plants.rs, Dec 4): coloured by where it is, a rainbow
    // drifting over a few blocks; grey out of the water (mesher's MARK_CORAL,
    // MARK_CORAL_DRY, in the second corner's word)
    if (si != 7u && (in.light.y & 0x20000u) != 0u && marked(in.tex)) {
        col = coral_colour(in, col);
    }
    // a log fire charred (mesher's MARK_CHARRED, in the fourth corner's
    // word; MARK_GLOW sets the same bit in all four, the first's with it)
    if (si != 7u && (in.light.w & 0x1000000u) != 0u && (in.light.x & 0x1000000u) == 0u && marked(in.tex)) {
        col = charred(col);
    }
    if (si == 7u && ((flags & 2u) != 0u || layer < 2048u)) {
        // a held or dropped thing of a book world's material (itemmesh::tint):
        // its pigment in the low byte of ao, which is 255 on every other entity
        let mc = in.ao & 255u;
        if (has_armor_pigment(in)) {
            let hi = max(col.r, max(col.g, col.b));
            let lo = min(col.r, min(col.g, col.b));
            let accents = mc == 0xC1u;
            let accent_texel = abs(col.a - 253.0 / 255.0) < 0.002;
            let glow = (flags & 32u) != 0u && abs(col.a - 254.0 / 255.0) < 0.002;
            if (select(hi - lo < 0.07, accent_texel, accents) && !glow) {
                let ink = vec3<f32>((in.light.xyz >> vec3<u32>(16u)) & vec3<u32>(255u)) / 255.0;
                let luma = dot(col.rgb, vec3<f32>(0.299, 0.587, 0.114));
                let tone = select(luma, hi, accents);
                col = vec4<f32>(ink * clamp(0.62 + (tone - 0.5) * 1.3, 0.1, 1.25), col.a);
            }
        } else if ((flags & 2u) != 0u && (mc & 0xE0u) == 0x80u) {
            // The pusher's atlas distinguishes the rock, green cap, and
            // facial details by their authored colours.
            let grass = mc & 31u;
            if (grass != 0u && col.g > col.r * 1.24 && col.g > col.b * 1.24) {
                col = in_pigment(col, grass);
            } else if (col.b > col.g && col.g > col.r && col.b - col.r < 0.08) {
                if (layer >= 2048u) {
                    let rock = material_texel(layer, fract(in.uv * 128.0));
                    let depth = dot(col.rgb, vec3<f32>(0.30, 0.59, 0.11)) - 0.42;
                    col = vec4<f32>(rock.rgb * clamp(1.0 + depth * 0.45, 0.85, 1.16), col.a);
                } else if (layer != 0u) {
                    col = in_pigment(col, layer);
                }
            }
        } else if ((mc & 0xE0u) == 0xA0u && (mc & 31u) != 0u) {
            col = in_pigment(col, mc & 31u);
        } else if (mc != 255u && (mc & 0xE0u) == 0x60u && (mc & 31u) != 0u) {
            // a full bucket of a world's water or lava (dims::mats::LIQUID_ONLY):
            // only the liquid in it takes the colour, its grey metal as ever
            let hi = max(col.r, max(col.g, col.b));
            let lo = min(col.r, min(col.g, col.b));
            if (hi - lo >= 0.07) {
                col = in_pigment(col, mc & 31u);
            }
        } else if (mc != 255u && (mc & 0x80u) == 0u && (mc & 31u) != 0u) {
            let hi = max(col.r, max(col.g, col.b));
            let lo = min(col.r, min(col.g, col.b));
            var metal = hi - lo < 0.07;
            let masked_tool = (mc & 32u) != 0u && has_item_finish(in);
            if (masked_tool) {
                metal = item_metal_texel(in);
            }
            if ((mc & 32u) == 0u || metal) {
                let lum = dot(col.rgb, vec3<f32>(0.30, 0.59, 0.11));
                // A written book's pale pages keep their own colour. A
                // tool's authored mask covers even its darkest steel pixels.
                let keep = select(0.0, smoothstep(0.42, 0.5, lum), (mc & 64u) != 0u);
                if (masked_tool) {
                    col = vec4<f32>(pigment_ink(col.rgb, mc & 31u), col.a);
                } else {
                    col = mix(col, in_pigment(col, mc & 31u), smoothstep(0.085, 0.115, lum) * (1.0 - keep));
                }
            }
        }
    }
    // a thing carried out of a world drawn in negative (mesher's MARK_NEGATIVE), in negative still
    if (si < 6u && (in.light.x & 0x20000u) != 0u && marked(in.tex)) {
        col = vec4<f32>(vec3<f32>(1.0) - col.rgb, col.a);
    }
    // a book's inverted world: every block's own colour in negative (its light and fog as ever)
    if (g.fog_color.w > 1.5) {
        col = vec4<f32>(vec3<f32>(1.0) - col.rgb, col.a);
    }
    return col;
}

// Magma stone's lava flows: its cracks (its texels at full alpha) show lava
// sliding along, down its sides and slowly across its top, and now and then
// a tongue of it spills over the stone, a dark crust at its edge. All in
// world space, so it runs on from one block to the next.
const MAGMA_DOWN: f32 = 0.22;    // blocks a second down the sides
const MAGMA_ACROSS: f32 = 0.08;  // blocks a second across the top
const MAGMA_SPILL: f32 = 0.73;   // the tongues: where the moving noise passes this
const MAGMA_CRUST: f32 = 0.05;   // and their crust, this far below it

// Lava's texel at `p` (in blocks: its tile repeats every block), this frame.
fn lava_texel(p: vec2<f32>) -> vec4<f32> {
    let code = u32(g.extra.w);
    let n = max(code & 63u, 1u);
    let l = i32(code >> 6u) + i32(u32(g.cam_pos.w * (1000.0 / 90.0)) % n);
    return textureSampleLevel(tiles, samp, fract(p), l, 0.0);
}

fn hash2(p: vec2<f32>) -> f32 {
    return fract(sin(dot(p, vec2<f32>(127.1, 311.7))) * 43758.5453);
}

fn vnoise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    let a = mix(hash2(i), hash2(i + vec2<f32>(1.0, 0.0)), u.x);
    let b = mix(hash2(i + vec2<f32>(0.0, 1.0)), hash2(i + vec2<f32>(1.0, 1.0)), u.x);
    return mix(a, b, u.y);
}

fn magma_flow(in: VOut, col: vec4<f32>) -> vec4<f32> {
    let si = (in.tex >> 16u) & 7u;
    let t = g.cam_pos.w;
    let across = si == 3u || si == 2u;
    // the face's texel grid in the world: x and z across a top, along and
    // down a side; and how far the lava has moved along it
    var q = in.wpos.xz;
    var flow = vec2<f32>(0.8, 0.6) * MAGMA_ACROSS * t;
    // a tongue's size in texels: round on top, long down the sides
    var cell = vec2<f32>(5.0, 5.0);
    if (!across) {
        q = vec2<f32>(in.wpos.x + in.wpos.z, -in.wpos.y);
        flow = vec2<f32>(0.0, MAGMA_DOWN * t);
        cell = vec2<f32>(2.5, 9.0);
    }
    let src = (floor(q * 16.0) + 0.5) / 16.0 - flow;
    let lava = vec4<f32>(lava_texel(src).rgb, 1.0);
    if (col.a > 0.998) {
        return lava;
    }
    // (a hot block of one frame, cinderstone or ember bricks, has lava in
    // its cracks alone: none spills over its rock)
    if (((in.tex >> 25u) & 63u) <= 1u) {
        return col;
    }
    let n = vnoise(src * 16.0 / cell);
    if (n > MAGMA_SPILL) {
        return lava;
    }
    if (n > MAGMA_SPILL - MAGMA_CRUST) {
        // its edge cooling to a dark crust (stone, so it doesn't glow)
        return vec4<f32>(mix(col.rgb, lava.rgb * 0.45, 0.6), col.a);
    }
    return col;
}

// The scene's alpha marks hot things for the last pass (post.wgsl), which
// makes the air shimmer over them: a hot texel of the world writes up to
// HOT_ALPHA (0 near, more as the fog takes it), everything else 1. (The
// hand in front, drawn with no fog, writes 1.)
const HOT_ALPHA: f32 = 0.25;

fn heat_mark(in: VOut, c: vec4<f32>) -> f32 {
    if (g.params.w <= 0.5 || !hot_texel(in.tex, c)) {
        return 1.0;
    }
    return HOT_ALPHA * fog_amount(in.wpos);
}

// The colour a generated world gives a block from where it lies, from the
// mesher (ao bits 24..31: palette in the low two bits, strength 0..63
// above), the way a biome colours grass in other games.
// The lands' greens (rgb the hue, a how bright against the plain green):
// the maple oak wood's autumn yellow-green, the mangrove swamp's deep
// green, the desert's sandy green.
const LAND_AUTUMN: vec4<f32> = vec4<f32>(0.62, 0.60, 0.15, 0.80);
const LAND_SWAMP: vec4<f32> = vec4<f32>(0.09, 0.30, 0.14, 0.56);
const MARSH_WATER: vec4<f32> = vec4<f32>(0.10, 0.36, 0.34, 0.62);
const LAND_DESERT: vec4<f32> = vec4<f32>(0.70, 0.68, 0.42, 1.0);
// the snow block's own colour (snow.png's average) and how much its
// texels' brightness varies against the grass top's (0.018 against 0.038)
const SNOW_LOOK: vec3<f32> = vec3<f32>(0.936, 0.955, 0.977);
const SNOW_GRAIN: f32 = 0.47;
// how far grass by snow goes to its colour, at strength 4 (`SNOW_REACH`
// off) to 7 (on it or right beside it: all but the snow itself)
const SNOW_MIX: vec4<f32> = vec4<f32>(0.55, 0.72, 0.87, 0.97);

// The colours of the materials of the worlds books write, by number
// (dims/adjectives.rs has the same list: a test holds them together).
fn pigment(i: u32) -> vec3<f32> {
    switch i {
        case 1u { return vec3<f32>(0.78, 0.13, 0.16); }
        case 2u { return vec3<f32>(0.92, 0.27, 0.16); }
        case 3u { return vec3<f32>(0.95, 0.48, 0.14); }
        case 4u { return vec3<f32>(0.93, 0.66, 0.17); }
        case 5u { return vec3<f32>(0.96, 0.82, 0.25); }
        case 6u { return vec3<f32>(0.93, 0.88, 0.56); }
        case 7u { return vec3<f32>(0.62, 0.82, 0.22); }
        case 8u { return vec3<f32>(0.30, 0.66, 0.24); }
        case 9u { return vec3<f32>(0.13, 0.40, 0.22); }
        case 10u { return vec3<f32>(0.45, 0.83, 0.62); }
        case 11u { return vec3<f32>(0.13, 0.58, 0.56); }
        case 12u { return vec3<f32>(0.55, 0.88, 0.94); }
        case 13u { return vec3<f32>(0.36, 0.64, 0.93); }
        case 14u { return vec3<f32>(0.16, 0.36, 0.82); }
        case 15u { return vec3<f32>(0.10, 0.14, 0.40); }
        case 17u { return vec3<f32>(0.30, 0.22, 0.68); }
        case 18u { return vec3<f32>(0.56, 0.32, 0.84); }
        case 19u { return vec3<f32>(0.80, 0.30, 0.74); }
        case 20u { return vec3<f32>(0.95, 0.56, 0.70); }
        case 21u { return vec3<f32>(0.96, 0.80, 0.80); }
        case 22u { return vec3<f32>(0.44, 0.10, 0.20); }
        case 23u { return vec3<f32>(0.60, 0.31, 0.16); }
        case 24u { return vec3<f32>(0.33, 0.21, 0.13); }
        case 25u { return vec3<f32>(0.82, 0.70, 0.50); }
        case 26u { return vec3<f32>(0.93, 0.90, 0.80); }
        case 27u { return vec3<f32>(0.95, 0.97, 1.00); }
        case 28u { return vec3<f32>(0.74, 0.77, 0.80); }
        case 29u { return vec3<f32>(0.42, 0.45, 0.50); }
        case 30u { return vec3<f32>(0.15, 0.14, 0.17); }
        case 31u { return vec3<f32>(0.80, 0.90, 0.98); }
        default { return vec3<f32>(1.0, 1.0, 1.0); }
    }
}
// A texel in a pigment: the pigment's colour at the texel's own
// brightness, most of the way (the rest stays as painted, so stone keeps
// its grain and wood its warmth).
const PIGMENT_K: f32 = 0.8;
// How much the keep's dark bricks are lifted before their green.
const KEEP_LIFT: f32 = 3.2;
// And its dark bricks (the old black ones), lifted less: round 9b.
const KEEP_LIFT_DARK: f32 = 2.4;
fn pigment_ink(rgb: vec3<f32>, i: u32) -> vec3<f32> {
    let p = pigment(i);
    let lum = dot(rgb, vec3<f32>(0.30, 0.59, 0.11));
    // A dark pigment darkens and a pale one lightens.
    let pl = dot(p, vec3<f32>(0.30, 0.59, 0.11));
    return min(p * lum / mix(pl, 0.55, 0.5), vec3<f32>(1.0));
}
fn in_pigment(c: vec4<f32>, i: u32) -> vec4<f32> {
    return vec4<f32>(mix(c.rgb, pigment_ink(c.rgb, i), PIGMENT_K), c.a);
}
// The seven colours a tree's own leaves take (adjectives.rs LEAF_PIGMENTS).
fn leaf_pigment(k: u32) -> u32 {
    switch k {
        case 1u { return 5u; }
        case 2u { return 3u; }
        case 3u { return 27u; }
        case 4u { return 30u; }
        case 5u { return 14u; }
        case 6u { return 19u; }
        default { return 2u; }
    }
}

// The leaf colour (1..7, 0 none) a tree of a wood of pigment `p` wears
// (adjectives.rs LEAF_OF, four bits each, eight to a word: `woods` tests it).
fn leaf_of(p: u32) -> u32 {
    var w = 0u;
    switch (p >> 3u) {
        case 0u { w = 0x01122770u; }
        case 1u { w = 0x55550000u; }
        case 2u { w = 0x27666650u; }
        default { w = 0x54433314u; }
    }
    return (w >> ((p & 7u) * 4u)) & 15u;
}

// A pack flower's stem texel (its alpha: bogflowers.rs STEM_ALPHA), and how
// much more saturated a stem is than the grass (bogflowers.rs STEM_SAT).
const STEM_ALPHA: f32 = 251.0 / 255.0;
const STEM_SAT: f32 = 1.55;
// HSV saturation times k, hue and value kept.
fn saturated(c: vec3<f32>, k: f32) -> vec3<f32> {
    let v = max(c.r, max(c.g, c.b));
    return max(vec3<f32>(v) - (vec3<f32>(v) - c) * k, vec3<f32>(0.0));
}
// A stem texel in its land's green: it comes painted in the plain grass's
// green made more saturated, so that is undone, the land's green put on as
// on the grass, and made more saturated again.
fn stem_green(c: vec4<f32>, code: u32) -> vec4<f32> {
    let plain = vec4<f32>(saturated(c.rgb, 1.0 / STEM_SAT), c.a);
    let t = tinted(plain, code);
    return vec4<f32>(saturated(t.rgb, STEM_SAT), c.a);
}

// A charred log's texel (gravity.rs, Dec 5): near black, its own grain
// kept as a faint dark grey, a little warmth in its lightest texels.
fn charred(c: vec4<f32>) -> vec4<f32> {
    let lum = dot(c.rgb, vec3<f32>(0.30, 0.59, 0.11));
    let v = 0.045 + 0.12 * lum;
    return vec4<f32>(vec3<f32>(v * 1.04, v, v * 0.96), c.a);
}

// Some charred logs still smoulder (Dec 5): a share of them, picked by a
// hash of the cell, show magma stone's lava veins (its full-alpha texels,
// a frame and a turn picked by the cell too) as a dull ember glow, only in
// patches and dim, breathing slowly. Gives the light the veins add (0 on
// every other texel); `fs_opaque` adds it after the lighting, so it shows
// at night.
const EMBER_SHARE: f32 = 0.35;     // of charred logs, how many smoulder
const EMBER_PATCH: f32 = 0.52;     // how much of such a log's faces (lower: more)
const EMBER_COL: vec3<f32> = vec3<f32>(0.62, 0.15, 0.035);
const EMBER_PULSE: f32 = 0.22;     // how much the glow breathes
fn ember(in: VOut, n: vec3<f32>) -> vec3<f32> {
    let si = (in.tex >> 16u) & 7u;
    if (si == 7u || (in.light.w & 0x1000000u) == 0u || (in.light.x & 0x1000000u) != 0u || !marked(in.tex) || g.water.w < 1.0) {
        return vec3<f32>(0.0);
    }
    let wp = in.wpos - g.shift.xyz;
    let cell = floor(wp - n * 0.01);
    let h = hash3(cell + vec3<f32>(0.37, 5.1, 2.9));
    if (h > EMBER_SHARE) {
        return vec3<f32>(0.0);
    }
    // the face's texel grid: across a top, along and down a side
    var q = wp.xz;
    if (abs(n.y) < 0.5) {
        q = vec2<f32>(select(wp.x, wp.z, abs(n.x) > 0.5), -wp.y);
    }
    var f = fract(q);
    let turn = u32(hash3(cell + vec3<f32>(9.3, 1.7, 4.4)) * 4.0);
    if ((turn & 1u) != 0u) { f = vec2<f32>(f.y, f.x); }
    if ((turn & 2u) != 0u) { f = vec2<f32>(1.0 - f.x, f.y); }
    let t = (floor(f * 16.0) + 0.5) / 16.0;
    let code = u32(g.water.w);
    let frames = max(code & 63u, 1u);
    let layer = i32((code >> 6u) + u32(hash3(cell + vec3<f32>(3.3, 8.8, 0.6)) * f32(frames)) % frames);
    let m = textureSampleLevel(tiles, samp, t, layer, 0.0);
    if (m.a < 0.998) {
        return vec3<f32>(0.0);
    }
    // only in patches: a smooth noise over the texels, so a vein runs a
    // little way and fades out
    let tp = (floor(wp * 16.0 - n * 0.1) + 0.5) / 16.0;
    let epatch = vnoise3(tp * 1.6 + cell * 3.1);
    if (epatch < EMBER_PATCH) {
        return vec3<f32>(0.0);
    }
    let edge = clamp((epatch - EMBER_PATCH) / 0.12, 0.0, 1.0);
    let lum = dot(m.rgb, vec3<f32>(0.30, 0.59, 0.11));
    let pulse = 1.0 - EMBER_PULSE * (0.5 + 0.5 * sin(g.cam_pos.w * 1.1 + h * 40.0));
    var e = EMBER_COL * (0.45 + 0.75 * lum) * edge * pulse;
    if (g.params.w > 0.5) {
        e = e * (1.0 - fog_amount(in.wpos));
    }
    return e;
}

fn tinted(c: vec4<f32>, code: u32) -> vec4<f32> {
    let pal = code & 3u;
    if (pal == 0u) {
        // a material's pigment (bits 2, 3 and 5..7; 16 alone is ice's mark)
        let p = ((code >> 2u) & 3u) | ((code >> 3u) & 28u);
        if (p == 0u || p == 16u) {
            return c;
        }
        return in_pigment(c, p);
    }
    if (pal == 3u && (code & 12u) == 0u && (code >> 5u) != 0u) {
        // a tree's own leaves, of a book world's wood
        return in_pigment(c, leaf_pigment(code >> 5u));
    }
    let k = f32(code >> 2u) / 63.0;
    if (pal == 1u) {
        // the deep caves' stone: a darker gray with a hint of purple the
        // deeper it lies
        // (not too dark: a torch beside it must still light it up)
        return vec4<f32>(c.rgb * mix(vec3<f32>(1.0), vec3<f32>(0.64, 0.60, 0.70), k), c.a);
    }
    // a land's own green (palettes 2 and 3: the land in bits 2..4, how
    // deep in it in bits 5..7), on the green of its grass and leaves only
    // (the land's top bit is the mark of the tree being chopped: see vs)
    let land = (code >> 2u) & 3u;
    if (pal == 2u && land == 0u && c.g > c.r * 1.04 && c.g > c.b * 1.04) {
        // Grass by snow uses strengths 4..7 (mesher's SNOW_GRASS).
        // Strengths 1..3 fade grass and tufts into white in snowy lands.
        // Only green texels are affected, so the dirt keeps its colour.
        let s = code >> 5u;
        let lum = dot(c.rgb, vec3<f32>(0.30, 0.59, 0.11));
        let white = min(SNOW_LOOK * (1.0 + (lum - 0.428) * SNOW_GRAIN), vec3<f32>(1.0));
        if (s >= 4u) {
            var k = SNOW_MIX.x;
            if (s == 5u) { k = SNOW_MIX.y; }
            if (s == 6u) { k = SNOW_MIX.z; }
            if (s == 7u) { k = SNOW_MIX.w; }
            return vec4<f32>(mix(c.rgb, white, k), c.a);
        }
        return vec4<f32>(mix(c.rgb, white, f32(s) / 3.0), c.a);
    }
    if (land == 2u && c.b > c.g * 1.04 && c.b > c.r * 1.04) {
        // the marsh's water: dark, between blue and green
        let lum = dot(c.rgb, vec3<f32>(0.30, 0.59, 0.11));
        let want = MARSH_WATER.rgb / dot(MARSH_WATER.rgb, vec3<f32>(0.30, 0.59, 0.11)) * lum * MARSH_WATER.a;
        return vec4<f32>(mix(c.rgb, want, f32(code >> 5u) / 7.0), c.a);
    }
    if (land != 0u && c.g > c.r * 1.04 && c.g > c.b * 1.04) {
        var hue = LAND_AUTUMN;
        if (land == 2u) {
            hue = LAND_SWAMP;
        } else if (land == 3u) {
            hue = LAND_DESERT;
        }
        let lum = dot(c.rgb, vec3<f32>(0.30, 0.59, 0.11));
        let want = hue.rgb / dot(hue.rgb, vec3<f32>(0.30, 0.59, 0.11)) * lum * hue.a;
        return vec4<f32>(mix(c.rgb, want, f32(code >> 5u) / 7.0), c.a);
    }
    return c;
}

// The face's normal, from how the surface's position changes across the
// screen. Derivatives have to be taken before anything is discarded.
fn face_n(in: VOut) -> vec3<f32> {
    return normalize(cross(dpdx(in.rel), dpdy(in.rel)));
}

// The texel a fragment falls in: where its middle is in the world (from how
// the position and the texture coordinate change across the screen) and
// which texel it is. Polished metal works its gleam out there, once per
// texel, so the gleam is pixel art. Derivatives again: before any discard.
struct Texel {
    // from the camera
    mid: vec3<f32>,
    at: vec2<i32>,
};

fn texel_of(in: VOut) -> Texel {
    let on_atlas = ((in.tex >> 19u) & 2u) != 0u;
    let ts = select(vec2<f32>(16.0), vec2<f32>(textureDimensions(atlas)), on_atlas);
    let t = in.uv * ts;
    let dpx = dpdx(in.rel);
    let dpy = dpdy(in.rel);
    let dtx = dpdx(t);
    let dty = dpdy(t);
    let det = dtx.x * dty.y - dtx.y * dty.x;
    let flat = abs(det) < 1e-9;
    let k = select(det, 1.0, flat);
    let d = floor(t) + 0.5 - t;
    let a = (dty.y * d.x - dty.x * d.y) / k;
    let b = (dtx.x * d.y - dtx.y * d.x) / k;
    var o: Texel;
    o.mid = select(in.rel + dpx * a + dpy * b, in.rel, flat);
    o.at = vec2<i32>(floor(t));
    return o;
}

// 2x2 ordered dither (a checker at half strength, as pixel art does it): a
// threshold 0..1 for a texel.
// Polished blocks' sliding band of light: how bright, how many bands a block,
// and how much of a band's spacing is lit.
const SHEEN: f32 = 0.5;
const SHEEN_BANDS: f32 = 0.7;
const SHEEN_WIDE: f32 = 0.22;

fn bayer2(p: vec2<i32>) -> f32 {
    var m = array<f32, 4>(0.0, 2.0, 3.0, 1.0);
    return (m[(p.x & 1) + (p.y & 1) * 2] + 0.5) / 4.0;
}

// The carried light on a surface: read in the open cell the face looks out
// into (half a block along `nv`, its normal turned to you), from the eight
// cell middles round that point, skipping solid cells, so it is smooth from
// texel to texel but never comes through a wall. Flat lighting reads just
// the one cell.
fn carried_light(wp: vec3<f32>, nv: vec3<f32>, mode: f32) -> vec3<f32> {
    if (g.carried.w < 0.5) {
        return vec3<f32>(0.0);
    }
    let p = wp + nv * 0.5 - g.carried.xyz;
    let size = f32(textureDimensions(carried_cells).x);
    if (any(p < vec3<f32>(1.0)) || any(p >= vec3<f32>(size - 1.0))) {
        return vec3<f32>(0.0);
    }
    if (mode < 0.5) {
        let v = textureLoad(carried_cells, vec3<i32>(floor(p)), 0);
        return v.rgb * (255.0 / 16.0);
    }
    let q = p - 0.5;
    let b = vec3<i32>(floor(q));
    let f = q - floor(q);
    var sum = vec3<f32>(0.0);
    var wsum = 0.0;
    for (var k = 0; k < 8; k = k + 1) {
        let o = vec3<i32>(k & 1, (k >> 1u) & 1, (k >> 2u) & 1);
        let v = textureLoad(carried_cells, b + o, 0);
        if (v.a > 0.5) {
            continue;
        }
        let w = select(1.0 - f.x, f.x, o.x == 1) * select(1.0 - f.y, f.y, o.y == 1) * select(1.0 - f.z, f.z, o.z == 1);
        sum = sum + v.rgb * w;
        wsum = wsum + w;
    }
    if (wsum < 0.0001) {
        return vec3<f32>(0.0);
    }
    return sum / wsum * (255.0 / 16.0);
}

// Blocky lighting: how much of each step between two light levels is
// dithered (0 hard bands, 1 dithered all the way across).
const BLOCKY_DITHER: f32 = 1.0;
// and how many steps it takes from one light level to the next (1: whole
// levels, hard-edged; 2: half levels, a smoother fall)
const BLOCKY_STEPS: f32 = 2.0;

fn lit(in: VOut, col: vec4<f32>, n: vec3<f32>, tx: Texel, opaque: bool) -> vec4<f32> {
    let flags = in.tex >> 19u;
    let si = (in.tex >> 16u) & 7u;
    let solid_terrain = opaque && si < 6u && (in.tex & 0x81108000u) == 0u;
    // a trim's glow (bit 24, itemmesh::FLAG_GLOW): the texels marked with
    // alpha 254 shine at full brightness whatever the light, breathing, a
    // glint running along them now and then. (Bit 24 with a frame count in
    // bits 25..30 is an animated block, lava or magma stone: not a trim.)
    let trim_glow = (flags & 32u) != 0u && ((in.tex >> 25u) & 63u) == 0u;
    if (trim_glow && col.a > 0.98 && col.a < 0.999) {
        var grgb = trim_shimmer(col.rgb, tx.at, g.cam_pos.w, (in.light.w >> 26u) & 15u);
        if ((flags & 8u) != 0u) {
            grgb = vec3<f32>(grgb.r * 0.6 + 0.4, grgb.g * 0.45, grgb.b * 0.45);
        }
        if (g.params.w > 0.5) {
            grgb = distance_fog(grgb, in.wpos);
        }
        return vec4<f32>(grgb, col.a);
    }
    // the lighting's size (settings): 0 a whole block face at a time, 1..4
    // squares of 8, 4, 2 and 1 texels, 5 smooth
    let mode = g.fog.w;
    let cells = select(pow(2.0, clamp(mode, 1.0, 4.0)), 16.0, mode > 4.5);
    // a pool's top: crests catch the light, troughs sit in shade
    var swell = 1.0;
    if ((in.tex & FLAG_WAVE) != 0u && ((in.tex >> 16u) & 7u) == 3u) {
        swell = 1.0 + (wave_h(in.wpos.xz - g.shift.xz, is_hot(in.tex)) - WAVE_MID) * WAVE_SHADE * (1.0 - wfx_still);
    }
    let breath = breathing();
    if (hot_texel(in.tex, col)) {
        // lava, and magma stone's cracks: they shine by themselves, hotter
        // as their glow breathes in
        var hot = (col.rgb * (HOT_GLOW + HOT_PULSE * breath) + col.rgb * col.rgb * HOT_WHITE) * swell;
        if (((in.tex >> 16u) & 7u) == 7u) {
            // a hot thing drawn as entities are (a lava bubble swelling out
            // of its pool): its sides turn from the light as theirs do, so
            // it stands up out of the lava glowing round it
            hot = hot * (f32(in.ao >> 24u) / 255.0);
        }
        if (g.params.w > 0.5) {
            hot = distance_fog(hot, in.wpos);
        }
        return vec4<f32>(hot, col.a);
    }
    var lv: vec4<f32>;
    var ao: f32 = 1.0;
    let hc = vec4<f32>(heat_of(in.light.x), heat_of(in.light.y), heat_of(in.light.z), heat_of(in.light.w));
    var heat: f32;
    if (mode < 0.5 || has_armor_pigment(in)) {
        let c = (in.ao >> 8u) & 0xFFFFu;
        lv = vec4<f32>(f32((c >> 12u) & 15u), f32((c >> 8u) & 15u), f32((c >> 4u) & 15u), f32(c & 15u));
        if ((in.ao >> 24u) == 128u && ((in.tex >> 16u) & 7u) == 3u) {
            // an ice block's top keeps its sky and one colour (its other
            // bits say where water lies beside it)
            let m = f32(c & 15u);
            lv = vec4<f32>(f32((c >> 4u) & 15u), m, m, m);
        }
        heat = (hc.x + hc.y + hc.z + hc.w) * 0.25;
        if (solid_terrain) {
            // Flat lighting still uses one light level for the whole face.
            // Its geometry keeps a small contact shadow on the tile grid.
            let t = (floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999)) * 8.0) + 0.5) / 8.0;
            ao = mix(1.0, corner_ao(in.ao, t), 0.70);
        }
    } else {
        var t = clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999));
        if (mode < 4.5 && (flags & 4u) == 0u) {
            // blocky lighting: one light value per square of texels
            t = (floor(t * cells) + 0.5) / cells;
        }
        let c00 = levels(in.light.x);
        let c10 = levels(in.light.y);
        let c01 = levels(in.light.z);
        let c11 = levels(in.light.w);
        lv = mix(mix(c00, c10, t.x), mix(c01, c11, t.x), t.y);
        heat = mix(mix(hc.x, hc.y, t.x), mix(hc.z, hc.w, t.x), t.y);
        ao = corner_ao(in.ao, t);
        if (((in.tex >> 16u) & 7u) == 7u) {
            // (an entity has no corner shadows: that byte is its material's pigment)
            ao = 1.0;
        }
        if (mode < 4.5 && (flags & 4u) == 0u) {
            // blocky: the light falls in whole levels, a square at a time,
            // so it steps away from a torch in pixel-art bands (smooth
            // lighting fades evenly),
            // and each band's edge is dithered into the next, a 4x4 pattern
            // on the block's own texels
            // (over BLOCKY_DITHER of the way from one level to the next)
            // (hard-edged: no dither between one band and the next)
            let th = 0.5;
            lv = floor(lv * BLOCKY_STEPS + vec4<f32>(th)) / BLOCKY_STEPS;
            heat = floor(heat * BLOCKY_STEPS + th) / BLOCKY_STEPS;
            ao = floor(ao * 6.0 + th) / 6.0;
        }
    }
    let sky = max(lv.x - g.fog.z, 0.0);
    // daylight takes on the sky's colour: warm at dawn and dusk, cool at night
    let day = clamp(g.sky_color.b, 0.0, 1.0);
    let tint = mix(mix(vec3<f32>(0.82, 0.87, 1.0), vec3<f32>(1.0), day), vec3<f32>(1.0, 0.85, 0.72), g.sunrise.a * 0.7);
    // glowing things close by (a skeleton's eyes) light what is around them
    // in their colour: a level falling by 1.5 a block, stepped by the texel
    let wp = (floor(in.wpos * cells) + 0.5) / cells;
    var glow = vec3<f32>(0.0);
    for (var i = 0u; i < 8u; i = i + 1u) {
        let pl = g.lights[i];
        // (a negative level is a light only polished metal shows)
        if (pl.w > 0.0) {
            let lev = floor(max(pl.w - distance(wp, pl.xyz) * 1.5, 0.0));
            glow = max(glow, g.light_cols[i].rgb * lev);
        }
    }
    if (((in.tex >> 16u) & 7u) == 7u) {
        // models take it more lightly, so a skeleton's bones still look like bone
        glow = glow * 0.5;
    }
    // a lantern carried about lights what is round you
    let nv = select(-n, n, dot(n, -in.rel) > 0.0);
    let held = carried_light(wp, nv, mode);
    // where hot blocks give the red light here (theirs, not a torch's), it
    // lies brighter than a torch's light of the same level, and breathes
    let share = clamp(1.0 - (lv.y - heat), 0.0, 1.0) * clamp(heat, 0.0, 1.0);
    let lift = share * (HEAT_LIFT + HEAT_SWAY * (2.0 * breath - 1.0));
    // night vision lifts every shadow to near full light
    var blk = max(max(max(lv.yzw + vec3<f32>(lift), glow), held), vec3<f32>(14.0 * g.extra.x));
    let glimmered_item = ((in.tex >> 16u) & 7u) == 7u && (in.light.w & 0x2000000u) != 0u;
    if (own_texel(in.tex, col) && ((in.light.w & 0x20000u) == 0u || glimmered_item)) {
        // mycelium's blue shines as the blue mushrooms' caps do, softly
        blk = max(blk, vec3<f32>(OWN_GLOW));
    }
    if ((in.light.x & 0x1000000u) != 0u && marked(in.tex) && ((in.tex >> 16u) & 7u) < 6u) {
        // a block of a glowing material (mesher's MARK_GLOW): lit by itself, softly
        blk = max(blk, vec3<f32>(OWN_GLOW - 1.0));
    }
    let b = brighten(max(curve(vec3<f32>(sky)) * tint, curve(blk)), g.params.z);
    var fs = face_shade(si);
    if (si == 7u) {
        // entities: Beta's two-light item shading, baked per quad into ao bits 24..31
        fs = f32(in.ao >> 24u) / 255.0;
    }
    if (solid_terrain) {
        let local_light = smoothstep(6.0, 15.0, max(blk.r, max(blk.g, blk.b)));
        fs *= mix(terrain_face_contrast(si), 1.0, local_light * 0.62);
        ao = mix(ao, 1.0, local_light * 0.13) * terrain_contact(in, cells, sky, local_light);
    }
    var rgb = col.rgb * b * fs * ao * swell;
    // (obsidian: polished, but only its purple glass gleams, not the black)
    let coloured_only = !has_armor_pigment(in) && (in.light.y & 0x10000u) != 0u && (in.light.x & 0x10000u) == 0u;
    let purple = col.b > col.g + 0.06 && col.r > col.g;
    let item_finish = has_item_finish(in);
    var surface_finish = true;
    if (item_finish) {
        surface_finish = item_metal_texel(in);
    }
    if ((flags & 16u) != 0u && (!coloured_only || purple) && surface_finish) {
        // polished iron gleams where it mirrors a light toward your eye: the
        // sun (or the moon, or the bright sky overhead) out in the open, and
        // every flame and glow close by in its own colour (a red torch's
        // gleam is red). Worked out once per texel and laid on in flat,
        // dithered steps, so the gleam is pixel art too.
        let v = normalize(-tx.mid);
        let nn = select(-n, n, dot(n, v) > 0.0);
        let r = reflect(-v, nn);
        let sun = g.sun_dir.xyz;
        let sun_height = select(g.sun_dir.w, sun.y, g.params.w > 0.5);
        let sunk = pow(max(dot(r, sun), 0.0), 12.0) * smoothstep(-0.1, 0.1, sun_height);
        let moonk = pow(max(dot(r, -sun), 0.0), 12.0) * 0.45 * smoothstep(-0.1, 0.1, -sun_height);
        let skyk = clamp(r.y, 0.0, 1.0) * 0.22;
        var spec = tint * (max(sunk, moonk) + skyk) * clamp(sky / 15.0, 0.0, 1.0);
        // (g.motion.y 1: the Graphics option's Low, which leaves this out)
        for (var i = 0u; i < 8u && g.motion.y < 0.5; i = i + 1u) {
            let pl = g.lights[i];
            // (light_cols' w 1: a glow that doesn't gleam, a trim's)
            if (pl.w != 0.0 && g.light_cols[i].w < 0.5) {
                let to = pl.xyz - g.cam_pos.xyz - tx.mid;
                let dist = max(length(to), 0.05);
                // a glow's light reaches level / 1.5 blocks; a gleam -level
                let reach = select(pl.w / 1.5, -pl.w, pl.w < 0.0);
                let fall = clamp(1.0 - dist / reach, 0.0, 1.0);
                spec = spec + g.light_cols[i].rgb * pow(max(dot(r, to / dist), 0.0), 20.0) * fall * fall * 2.2;
            }
        }
        if (si != 7u) {
            // a block of polished metal is all flat faces, which mirror a
            // light all at once or not at all: a soft band of light lies
            // across them too, and slides along as you walk round
            let wm = tx.mid + g.cam_pos.xyz;
            let band = fract((wm.x + wm.y + wm.z) * SHEEN_BANDS + dot(g.cam_pos.xyz, vec3<f32>(0.31, 0.17, 0.27)));
            let sheen = 1.0 - clamp(abs(band - 0.5) / SHEEN_WIDE, 0.0, 1.0);
            spec = spec + vec3<f32>(max(b.r, max(b.g, b.b))) * sheen * SHEEN;
        }
        if (item_finish) {
            // A small seam of reflected light travels over the tool's
            // material. It is still lit by the room, never self-emissive.
            let phase = fract(g.cam_pos.w / 3.7 + f32((in.tex & 0x7FFFu) % 31u) * 0.071);
            let diagonal = f32(tx.at.x + tx.at.y);
            let band = max(0.0, 1.0 - abs(diagonal - (phase * 46.0 - 8.0)) / 2.8);
            spec += vec3<f32>(max(b.r, max(b.g, b.b)) * band * 0.35);
        }
        let m = max(spec.r, max(spec.g, spec.b));
        let lv = floor(clamp((m - 0.08) * 3.4, 0.0, 3.0) + bayer2(tx.at));
        if (lv > 0.5) {
            let hue = spec / max(m, 0.001);
            let st = select(select(0.12, 0.3, lv > 1.5), 0.55, lv > 2.5);
            rgb = mix(rgb, hue, st * 0.8) + rgb * st * 0.2;
        }
    }
    if ((flags & 8u) != 0u) {
        // hurt flash: Beta's red overlay
        rgb = vec3<f32>(rgb.r * 0.6 + 0.4 * b.r, rgb.g * 0.45, rgb.b * 0.45);
    }
    if (g.params.w > 0.5) {
        rgb = distance_fog(rgb, in.wpos);
    }
    return vec4<f32>(rgb, col.a);
}

// Keep bridge decks readable, with ordered holes around the character's
// silhouette in the cutaway. Holes never write depth over the player.
fn iso_cutaway(in: VOut) -> bool {
    if (g.iso_feet.w <= 0.0) { return false; }
    let props = ((in.tex >> 16u) & 7u) != 7u && marked(in.tex) && (in.light.x & 0x2000000u) == 0u;
    if (props && (in.light.y & 0x2000000u) != 0u) { return true; }
    if (g.iso_toward.w <= 0.0) { return false; }
    let height = in.wpos.y - g.iso_feet.y;
    if (height <= 0.65) { return false; }
    let bridge = g.iso_stone_bridge;
    let offset = abs(in.wpos.xz - bridge.xz);
    let stone = props && bridge.w > 0.0 && in.wpos.y >= bridge.y - 1.0 && in.wpos.y < bridge.y + 2.05
        && any(offset > g.iso_moat.xy) && all(offset <= g.iso_moat.zw) && min(offset.x, offset.y) <= 2.5;
    let wood = props && (in.light.w & 0x2000000u) != 0u;
    if (!wood && !stone) { return false; }
    let delta = in.wpos - g.iso_feet.xyz - vec3<f32>(0.0, 0.9, 0.0);
    let depth = dot(delta, g.iso_toward.xyz);
    let across = length(delta - g.iso_toward.xyz * depth);
    let fade = (1.0 - smoothstep(1.15, 2.6, across)) * smoothstep(0.08, 0.6, depth) * smoothstep(0.65, 1.18, height);
    return bayer4(vec2<i32>(in.clip.xy)) < 0.86 * fade;
}

// The isometric cutaway away from dungeon rooms (isomask.rs). Each fragment
// looks up the cell its block is in: a face belongs to the block behind it.
const ISO_MASK_SIZE = vec3<i32>(64, 32, 64);

fn iso_cell(in: VOut) -> vec3<i32> {
    let shade = (in.tex >> 16u) & 7u;
    var p = in.wpos;
    if (shade < 6u) {
        let n = array<vec3<f32>, 6>(
            vec3<f32>(-1.0, 0.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, -1.0, 0.0),
            vec3<f32>(0.0, 1.0, 0.0), vec3<f32>(0.0, 0.0, -1.0), vec3<f32>(0.0, 0.0, 1.0));
        p = p - n[shade] * 0.02;
    }
    return vec3<i32>(floor(p));
}

// The player's own model (and what they hold) is always drawn, in the
// cutaway and in a dungeon room's box alike.
fn iso_player_part(in: VOut) -> bool {
    if (g.iso_feet.w <= 0.0 || ((in.tex >> 16u) & 7u) != 7u) { return false; }
    let d = in.wpos - g.iso_feet.xyz;
    return length(d.xz) < 1.1 && d.y > -0.4 && d.y < 2.5;
}

fn room_hidden(in: VOut) -> bool {
    return outside_room(in.wpos) && !iso_player_part(in);
}

fn iso_masked(in: VOut) -> bool {
    if (g.iso_mask_at.w <= 0.0 || iso_player_part(in)) { return false; }
    let cell = iso_cell(in);
    let rel = cell - vec3<i32>(floor(g.iso_mask_at.xyz + 0.5));
    var shown = g.iso_mask_at.w - 1.0;
    if (all(rel >= vec3<i32>(0)) && all(rel < ISO_MASK_SIZE)) {
        let v = textureLoad(iso_mask, cell & (ISO_MASK_SIZE - 1), 0).r;
        if (((in.tex >> 16u) & 7u) == 7u) {
            // mobs and dropped things: drawn wherever the player's space is
            shown = select(0.0, 1.0, (v & 128u) != 0u);
        } else {
            shown = f32(v & 127u) / 127.0;
        }
    }
    return shown < 0.999 && bayer4(vec2<i32>(in.clip.xy)) >= shown;
}

// The original game's screen-space fall fade. Surviving pixels keep the
// liquid's authored opacity, and holes do not write past their surface.
fn liquid_tip_discard(in: VOut) -> bool {
    if (in.liquid_coverage >= 1.0) {
        return false;
    }
    let dither = fract(52.9829189 * fract(dot(floor(in.clip.xy), vec2<f32>(0.06711056, 0.00583715))));
    return dither >= in.liquid_coverage;
}

// The mesher stores the flow direction in eight-tile steps on each face.
fn liquid_flow_offset(run: f32, speed: f32) -> vec2<f32> {
    var offset = vec2<f32>(0.0, select(-1.0, 1.0, run > 9.5) * WATER_FALLS);
    if (run < 8.5) {
        let angle = (run - 1.0) * 0.7853982;
        offset = -vec2<f32>(cos(angle), sin(angle)) * WATER_RUNS;
    }
    return floor(offset * (speed * g.cam_pos.w * 16.0)) / 16.0;
}

@fragment
fn fs_opaque(raw: VOut) -> @location(0) vec4<f32> {
    var in = raw;
    if (room_hidden(in) || iso_masked(in) || iso_cutaway(in) || liquid_tip_discard(in) || outside_fog_edge(in)) { discard; }
    let n = face_n(in);
    var sample = in;
    let layer = in.tex & 0x7FFFu;
    let lava = u32(g.extra.w);
    if (layer >= (lava >> 6u) && layer < (lava >> 6u) + (lava & 63u) && in.uv.x > 3.5) {
        let run = floor((in.uv.x + 3.5) / 8.0);
        in.uv.x -= run * 8.0;
        sample = in;
        sample.uv = fract(in.uv + liquid_flow_offset(run, LAVA_WAVE_SPEED));
    }
    if (marked(in.tex) && ((in.tex >> 16u) & 7u) != 7u
        && (in.light.w & 0x1000000u) == 0u && ((in.light.y & in.light.z) & 0x1000000u) != 0u) {
        sample.uv = fract(in.uv + vec2<f32>(0.0, floor(g.cam_pos.w * 7.0) / 16.0));
    }
    let tx = texel_of(in);
    let c = shade(sample);
    let rim = select(1.0, 0.84, (in.tex & 0x41000000u) == 0x40000000u);
    return vec4<f32>(lit(in, c, n, tx, true).rgb * rim + ember(in, n), heat_mark(in, c));
}

// A texel's own number 0..1, the same every frame.
fn texel_hash(p: vec2<i32>) -> f32 {
    var h = u32(p.x) * 374761393u + u32(p.y) * 668265263u;
    h = (h ^ (h >> 13u)) * 1274126177u;
    h = h ^ (h >> 16u);
    return f32(h & 0xFFFFu) / 65535.0;
}

@fragment
fn fs_cutout(in: VOut, @builtin(front_facing) ff: bool) -> @location(0) vec4<f32> {
    if (room_hidden(in) || iso_masked(in) || iso_cutaway(in) || outside_fog_edge(in)) { discard; }
    // a cobweb (the mesher's SEA_WEB) shows each face from its own side
    // only, as the user's Blockbench model does: its two faces back to back
    // are different pictures, and each would show through the other's holes
    if (!ff && (in.tex & 0x100000u) != 0u && ((in.tex >> 5u) & 7u) == 7u && (in.tex & 31u) == 0u && ((in.tex >> 16u) & 7u) != 7u) {
        discard;
    }
    // a pack flower's sheet (mesher's plant_code, PLANT_ONE_SIDED): each
    // of its two faces from its own side only, as the pack means. A
    // sunflower's back is green and not where its front's seeds are, and
    // showed through the front's holes
    if (!ff && (in.tex & 0x100000u) != 0u && (in.tex & 7u) != 0u && (in.tex & 0x80u) != 0u && ((in.tex >> 16u) & 7u) != 7u) {
        discard;
    }
    let n = face_n(in);
    let tx = texel_of(in);
    let c = shade(in);
    let entity = ((in.tex >> 16u) & 7u) == 7u;
    let material = entity && (in.tex & 0x100000u) == 0u && (in.tex & 0x7FFFu) >= 2048u;
    if (entity && (in.tex & FLAG_WAVE) != 0u && (c.a <= 0.98 || c.a >= 0.999)) {
        discard;
    }
    let coverage = select(0.5, bayer4(vec2<i32>(in.clip.xy)), material);
    if (c.a < coverage) {
        discard;
    }
    if (in.light.x == VOID_SKIN && (in.ao & 0xFFFFFFu) == VOID_SKIN_AO) {
        // the Pebble Cape's wearer, the void all over (tier_capes.rs)
        return vec4<f32>(void_skin(in, c), 1.0);
    }
    // The leaves round a player standing in them (leaf_fade.rs) keep one
    // pixel in five, easing back to whole over the last block of the reach,
    // so the pile they're in doesn't wall off the view.
    if (g.leaf_fade.w > 0.0 && !entity && ((in.ao >> 24u) & 3u) == 3u && (in.tex & 0x100000u) == 0u) {
        let far = distance(in.wpos, g.leaf_fade.xyz);
        let keep = mix(0.2, 1.0, smoothstep(g.leaf_fade.w - 1.0, g.leaf_fade.w, far));
        if (bayer4(vec2<i32>(in.clip.xy)) >= keep) {
            discard;
        }
    }
    var rgb = lit(in, c, n, tx, false).rgb * in.leaf_shade;
    if (in.light.x == LOGO_INK && in.ao == LOGO_INK_AO) {
        // the title's name, written in portal (title.rs)
        return vec4<f32>(logo_ink(in), 1.0);
    }
    // a tree's leaves wear a darker rim: a leaf texel with nothing beside it
    // (a clear texel of its own picture) is drawn in a darker shade of its
    // own colour. LEAF_OUTLINE is how dark (1.0: no outline at all).
    if (LEAF_OUTLINE < 1.0 && ((in.tex >> 16u) & 7u) != 7u && ((in.ao >> 24u) & 3u) == 3u && (in.tex & 0x100000u) == 0u) {
        let l = i32(in.tex & 0x7FFFu);
        let px = 1.0 / vec2<f32>(textureDimensions(tiles));
        let a = min(
            min(textureSampleLevel(tiles, samp, in.uv + vec2<f32>(px.x, 0.0), l, 0.0).a, textureSampleLevel(tiles, samp, in.uv - vec2<f32>(px.x, 0.0), l, 0.0).a),
            min(textureSampleLevel(tiles, samp, in.uv + vec2<f32>(0.0, px.y), l, 0.0).a, textureSampleLevel(tiles, samp, in.uv - vec2<f32>(0.0, px.y), l, 0.0).a));
        if (a < 0.5) {
            rgb = rgb * LEAF_OUTLINE;
        }
    }
    // crumbling away (a skeleton in the sun, bits 25.. of tex): the texels go
    // one at a time, each flaring pale gold just before it goes
    let dis = f32((in.tex >> 25u) & 63u) / 63.0;
    if (dis > 0.0) {
        let h = texel_hash(tx.at);
        if (h < dis) {
            discard;
        }
        // a thin edge: a few texels at a time, so it reads as sparks
        // running over the bone rather than a gold coat
        if (h < dis + min(0.06, dis * 1.5)) {
            rgb = mix(rgb, vec3<f32>(1.0, 0.88, 0.6), 0.75);
        }
    }
    // an enchanted thing held or lying about glimmers (rareloot::MESH_GLIMMER)
    if (((in.tex >> 16u) & 7u) == 7u && (in.light.w & 0x2000000u) != 0u) {
        // (a soul's two kinds, 4 and 5: a third bit, read only where no trim
        // glows: rareloot::MESH_GLIMMER_SOUL)
        let soul_kind = select(0u, ((in.light.w >> 26u) & 1u) << 2u, (in.tex & 0x1000000u) == 0u);
        let ink = magic_glimmer(rgb, vec2<f32>(tx.at), g.cam_pos.w, in.tex & 0xFFFFu, ((in.light.w >> 16u) & 3u) | soul_kind);
        let fade = select(1.0, 1.0 - fog_amount(in.wpos), g.params.w > 0.5);
        rgb = mix(rgb, ink, fade);
    }
    return vec4<f32>(rgb, heat_mark(in, c));
}

// Cloud blocks, as Root & Ruin drew them (its renderer.js "CLOUD PASS"; the
// mesher's `cloud`, cloudblock.rs). The mesher marks a cloud's faces by
// their uv: v is 64 up on the cloud's own faces and 128 up on the puff
// shell round it, u is 4 times the block's own thickness level (0..15 over
// 60%..100%) up. Each corner's thickness rides in the low two bits of its
// light word's green and blue. A face is the block's own thickness in its
// middle, meeting its neighbours' at its edges; dense cores wash to white,
// thin rims keep a cool blue, undersides shade into volume, and the puff
// shell is a faint 20 to 40% mist. Light is taken as its brightness only, so
// a coloured torch or a red sunset doesn't stain the cloud. Pixel art: the
// thickness is read once per texel.
const CLOUD_DENSITY: f32 = 1.0;
const CLOUD_TOP_FADE: f32 = 0.48;
const CLOUD_DEPTH: f32 = 0.82;
const CLOUD_SUNLIGHT: f32 = 0.72;
const CLOUD_SELF_SHADOW: f32 = 0.58;
const CLOUD_EDGE_EROSION: f32 = 0.42;
const CLOUD_ATMOSPHERE: f32 = 0.52;
const CLOUD_TEXTURE_CONTRAST: f32 = 1.0;

fn cloud_hash(p: vec3<f32>) -> f32 {
    return fract(sin(dot(p, vec3<f32>(127.1, 311.7, 74.7))) * 43758.5453123);
}

fn cloud_noise(p: vec3<f32>) -> f32 {
    let i = floor(p);
    var f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    let n000 = cloud_hash(i);
    let n100 = cloud_hash(i + vec3<f32>(1.0, 0.0, 0.0));
    let n010 = cloud_hash(i + vec3<f32>(0.0, 1.0, 0.0));
    let n110 = cloud_hash(i + vec3<f32>(1.0, 1.0, 0.0));
    let n001 = cloud_hash(i + vec3<f32>(0.0, 0.0, 1.0));
    let n101 = cloud_hash(i + vec3<f32>(1.0, 0.0, 1.0));
    let n011 = cloud_hash(i + vec3<f32>(0.0, 1.0, 1.0));
    let n111 = cloud_hash(i + vec3<f32>(1.0, 1.0, 1.0));
    return mix(mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y), mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y), f.z);
}

// a corner's thickness (0.6..1)
fn cloud_corner(w: u32) -> f32 {
    return 0.6 + 0.4 * f32(((w >> 16u) & 3u) | (((w >> 24u) & 3u) << 2u)) / 15.0;
}

// How bright the light falling on a cloud is (its sky light and the light
// of things that glow, as `lit` takes them, then as one grey).
fn cloud_light(in: VOut, t: vec2<f32>) -> f32 {
    let lv = mix(mix(levels(in.light.x), levels(in.light.y), t.x), mix(levels(in.light.z), levels(in.light.w), t.x), t.y);
    let sky = max(lv.x - g.fog.z, 0.0);
    let day = clamp(g.sky_color.b, 0.0, 1.0);
    let tint = mix(mix(vec3<f32>(0.82, 0.87, 1.0), vec3<f32>(1.0), day), vec3<f32>(1.0, 0.85, 0.72), g.sunrise.a * 0.7);
    let wp = (floor(in.wpos * 16.0) + 0.5) / 16.0;
    var glow = vec3<f32>(0.0);
    for (var i = 0u; i < 8u; i = i + 1u) {
        let pl = g.lights[i];
        if (pl.w > 0.0) {
            glow = max(glow, g.light_cols[i].rgb * floor(max(pl.w - distance(wp, pl.xyz) * 1.5, 0.0)));
        }
    }
    let blk = max(max(lv.yzw, glow), vec3<f32>(14.0 * g.extra.x));
    let b = brighten(max(curve(vec3<f32>(sky)) * tint, curve(blk)), g.params.z);
    return dot(b, vec3<f32>(0.299, 0.587, 0.114));
}

// Root & Ruin lit and shaded its clouds in linear colour, with its own face
// shades (mesher.js TERRAIN_FACE_SHADE) and a 1.15 light curve, and showed
// the result in sRGB: so a cloud's shadowed sides stay pale.
fn cloud_shade(si: u32) -> f32 {
    switch si {
        case 0u, 1u: { return 0.82; }
        case 2u: { return 0.55; }
        case 4u, 5u: { return 0.74; }
        default: { return 1.0; }
    }
}

fn cloud_lin(c: vec3<f32>) -> vec3<f32> {
    return select(pow((c + 0.055) / 1.055, vec3<f32>(2.4)), c / 12.92, c <= vec3<f32>(0.04045));
}

fn cloud_srgb(c: vec3<f32>) -> vec3<f32> {
    let k = clamp(c, vec3<f32>(0.0), vec3<f32>(1.0));
    return select(1.055 * pow(k, vec3<f32>(1.0 / 2.4)) - 0.055, k * 12.92, k <= vec3<f32>(0.0031308));
}

fn cloud_frag(raw: VOut, n0: vec3<f32>) -> vec4<f32> {
    var in = raw;
    let lvl = floor(raw.uv.x / 4.0);
    in.uv = vec2<f32>(raw.uv.x - lvl * 4.0, raw.uv.y - 64.0);
    let own = 0.6 + 0.4 * lvl / 15.0;
    // once per texel
    let t = (floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999)) * 16.0) + 0.5) / 16.0;
    let edge = mix(mix(cloud_corner(in.light.x), cloud_corner(in.light.y), t.x), mix(cloud_corner(in.light.z), cloud_corner(in.light.w), t.x), t.y);
    // the block's own thickness in the middle of a top face, its
    // neighbours' at its edges (a quintic over the half face)
    var inner = clamp(min(min(t.x, 1.0 - t.x), min(t.y, 1.0 - t.y)) * 2.0, 0.0, 1.0);
    inner = inner * inner * inner * (inner * (inner * 6.0 - 15.0) + 10.0);
    let si = (in.tex >> 16u) & 7u;
    let top = select(0.0, 1.0, si == 3u);
    let density = mix(edge, mix(edge, own, inner), top);
    // the face's normal, turned out of the cloud (back faces are culled)
    let nrm = select(-n0, n0, dot(n0, -in.rel) > 0.0);
    // (the corner thicknesses sit where `shade` reads the mesher's marks:
    // a cloud has none)
    var unmarked = in;
    unmarked.light = in.light & vec4<u32>(0xFCFCFCFCu);
    let shown = shade(unmarked);
    let tex = vec4<f32>(cloud_lin(shown.rgb), shown.a);
    let daylight = smoothstep(0.10, 0.50, clamp(g.sky_color.b, 0.0, 1.0));
    var col = tex.rgb * max(pow(cloud_light(in, t) * cloud_shade(si), 1.15), 0.004);
    // moonlight: a dim blue-grey floor, never a glow
    col = max(col, tex.rgb * vec3<f32>(0.035, 0.045, 0.065) * (1.0 - daylight));
    // the dense core washes to white by day
    let core = smoothstep(0.60, 0.94, density);
    // (toward the texture's own brightness: white for a cloud, a grey for a
    // rain cloud, which the old game didn't have)
    col = mix(col, vec3<f32>(min(dot(tex.rgb, vec3<f32>(0.299, 0.587, 0.114)) * 1.02, 1.0)), core * CLOUD_DEPTH * 0.34 * daylight);
    // the sun's side, and the undersides shading into the thick of it
    let wp = (floor((in.wpos - g.shift.xyz) * 16.0) + 0.5) / 16.0;
    let sun_facing = max(0.0, dot(nrm, normalize(g.sun_dir.xyz)));
    col = col * mix(1.0, 0.70 + sun_facing * 0.42, CLOUD_SUNLIGHT * daylight);
    let under = 1.0 - smoothstep(-0.14, 0.72, nrm.y);
    let puffn = mix(cloud_noise(wp * 0.075 + vec3<f32>(19.0, -7.0, 11.0)), cloud_noise(wp * 0.185 + vec3<f32>(-4.0, 13.0, 2.0)), 0.38);
    let thick = clamp(density * 0.78 + (1.0 - puffn) * 0.16, 0.0, 1.0);
    col = col * (1.0 - CLOUD_SELF_SHADOW * mix(0.24, 1.0, daylight) * thick * under * 0.48);
    // thin rims keep a pale sky-blue
    let blue = (1.0 - smoothstep(0.60, 0.94, density)) * daylight;
    let hi = max(col.r, max(col.g, col.b));
    col = mix(col, hi * vec3<f32>(0.78, 0.88, 1.04), blue * 0.42);
    // the texture's low grains read a little deeper
    let luma = dot(tex.rgb, vec3<f32>(0.299, 0.587, 0.114));
    col = col * (1.0 - clamp((0.986 - luma) * 5.0, 0.0, 0.16) * CLOUD_TEXTURE_CONTRAST);
    // the thinnest tips break up
    let eroded = density + (cloud_noise(wp * 0.115 + vec3<f32>(7.0, 3.0, -11.0)) - 0.5) * CLOUD_EDGE_EROSION * 0.30;
    if (smoothstep(0.42, 0.67, eroded) < 0.055) {
        discard;
    }
    let alpha = clamp(density * CLOUD_DENSITY, 0.0, 1.0);
    col = col * (1.0 - top * CLOUD_TOP_FADE * 0.15 * mix(0.20, 1.0, daylight));
    col = cloud_srgb(col) * g.cloud_ink.rgb;
    if (g.params.w > 0.5) {
        col = mix(col, fog_col(in.wpos), fog_amount(in.wpos) * mix(0.72, 1.0, CLOUD_ATMOSPHERE));
    }
    return vec4<f32>(col, alpha);
}

@fragment
fn fs_trans(raw: VOut) -> @location(0) vec4<f32> {
    if (room_hidden(raw) || iso_masked(raw) || iso_cutaway(raw) || liquid_tip_discard(raw)) { discard; }
    let visibility = 1.0 - edge_fog_amount(raw.wpos);
    if (visibility <= 0.0) { discard; }
    let n = face_n(raw);
    // Dynamic actor quads on the water surface carry this spare bit with
    // animation frames disabled. The five bits below it are the reflected
    // actor's distance and the camera's clearance, packed by the CPU.
    if ((raw.tex & 0x41000000u) == 0x40000000u) {
        if (g.water.x > 0.0) { discard; }
        let reflected = shade(raw);
        if (reflected.a < 0.3) { discard; }
        let color = lit(raw, reflected, n, texel_of(raw), false).rgb;
        let strength = f32((raw.tex >> 25u) & 31u) / 31.0;
        return vec4<f32>(color * vec3<f32>(0.73, 0.82, 0.90), reflected.a * 0.16 * strength * visibility);
    }
    // A cloud block's faces (mesher's `cloud`: v 64 up).
    if (raw.uv.y >= 64.0 && raw.uv.y <= 65.0 && (raw.tex & 0x100000u) == 0u) {
        let cloud = cloud_frag(raw, n);
        return vec4<f32>(cloud.rgb, cloud.a * visibility);
    }
    // running water: the mesher wrote which way it runs into the whole part
    // of u (8 a step); its picture slides that way
    let run = floor((raw.uv.x + 3.5) / 8.0);
    // (below zero: how calm a pond lies, waterfx.wgsl)
    wfx_still = still_of(raw.uv.x);
    var in = raw;
    in.uv = vec2<f32>(raw.uv.x - run * 8.0, raw.uv.y);
    var slid = in;
    var wrapped = in;
    if (run > 0.5) {
        slid.uv = in.uv + liquid_flow_offset(run, 1.0);
        wrapped.uv = fract(slid.uv);
    }
    let tx = texel_of(slid);
    let c = shade(wrapped);
    if (c.a < 0.01) {
        discard;
    }
    var o = lit(in, c, n, tx, false);
    // water seen from the air thickens with its depth: the deeper it is
    // under a spot of its surface, the less of the bottom shows through
    // and the darker and bluer it is (the mesher tells each corner of the
    // surface its depth, in half blocks: `Builder::water_fog`)
    if ((in.tex & FLAG_WAVE) != 0u && !is_hot(in.tex) && ((in.tex >> 16u) & 7u) == 3u && g.water.x <= 0.0) {
        let t = clamp(in.uv, vec2<f32>(0.0), vec2<f32>(1.0));
        // (waterfx.wgsl: a corner on the shore is marked depth 0, and takes its neighbours')
        let d = water_depth(in, t);
        let fog = 1.0 - exp(-d * WATER_FOG);
        // (a book world's water of its own colour darkens in that colour, not toward the sea's blue)
        let code = in.ao >> 24u;
        let deep = select(WATER_DEEP_TINT, vec3<f32>(0.62), code != 0u && (code & 3u) == 0u);
        o = vec4<f32>(mix(o.rgb, o.rgb * deep, fog), mix(o.a, WATER_FOG_MOST, fog));
        // the sun's glints and the surf on the shore (waterfx.wgsl)
        o = water_fx(in, n, tx, o);
    }
    return vec4<f32>(o.rgb, o.a * visibility);
}

// How fast running water's picture slides along its top and down its
// sides (tiles a second).
const WATER_RUNS: f32 = 0.9;
const WATER_FALLS: f32 = 1.6;

// How fast water thickens with depth (per half block), how solid the
// deepest gets, and what the deep does to its colour.
const WATER_FOG: f32 = 0.17;
const WATER_FOG_MOST: f32 = 0.985;
const WATER_DEEP_TINT: vec3<f32> = vec3<f32>(0.5, 0.66, 0.9);

// A water surface corner's depth (0..15 half blocks).
fn deep_of(w: u32) -> f32 {
    return f32(((w >> 16u) & 3u) | ((w >> 22u) & 12u));
}

// Crystal (magma crystal) is seen through and wavy, as Root & Ruin's crystal
// blocks were: each face shows the world behind it, shifted by two slow
// ripples and a grain fixed to the crystal, blurred and frosted a little,
// coloured by the crystal as stained glass colours what's behind it, then
// mixed with the crystal's own glowing colour and the lava inside it.
const CRYSTAL_TINT: f32 = 0.24;    // how much of its own colour shows
const CRYSTAL_CLEAR: f32 = 0.35;   // what's behind keeps this much of itself...
const CRYSTAL_STAIN: f32 = 0.9;    // ...and takes this much of the crystal's colour
const CRYSTAL_GLOW: f32 = 0.45;    // in the dark its own colour shows this much more of the rest
const CRYSTAL_DISTORT: f32 = 6.5;  // how far the ripples shift what's behind (px on 720 rows)
const CRYSTAL_FROST: f32 = 0.5;    // how blurred and hazy what's behind is
const CRYSTAL_FLOW: f32 = 0.7;     // how fast the ripples run
const CRYSTAL_SELF: f32 = 0.8;     // in the dark it still shines this much of its own colour
// Rime crystal (the Crystal Block) is clearer (the user, Dec 4: "it's not
// see thru"): most texels show what's behind, its facets its own colour.
const RIME_TINT: f32 = 0.12;       // its own colour on its clear texels
const RIME_CLEAR: f32 = 0.75;      // what's behind keeps this much of itself...
const RIME_STAIN: f32 = 0.4;       // ...and takes this much of the crystal's colour
const RIME_GLOW: f32 = 0.18;       // in the dark, this much more of its own colour
const RIME_FACET: f32 = 0.5;       // texels this bright (raw) are its facets...
const RIME_FACET_K: f32 = 0.8;     // ...and show this much of its own colour
// the heart and mana crystals (`gem`): glass catching the light. Their pale
// glints (the darkest of a texel's r, g, b from GEM_PALE.x up to .y) are the
// clearest part, a sheen of their colour over what's behind; their deep body
// colour the most solid
const GEM_PALE: vec2<f32> = vec2<f32>(0.3, 0.6);
const GEM_BODY: f32 = 0.8;         // its own colour on its body texels
const GEM_GLINT: f32 = 0.12;       // ...and on its glints
const GEM_CLEAR: f32 = 0.85;       // what's behind a glint keeps this much...
const GEM_SHEEN: f32 = 0.35;       // ...and takes on this much of its light
const GEM_GLOW: f32 = 0.15;        // in the dark, this much more of its body colour

fn behind_at(uv: vec2<f32>) -> vec3<f32> {
    return textureSampleLevel(behind, behind_samp, uv, 0.0).rgb;
}

// Lava flows inside magma crystal: veins of it, lava's own moving picture,
// creeping down the sides and drifting across the tops, a texel at a time
// and in world space, so a vein runs on from one block to the next, seen a
// little way under the face. It shines by itself, whatever the light.
const CRYSTAL_LAVA: f32 = 0.32;       // how much of the crystal the veins fill
const CRYSTAL_LAVA_DEPTH: f32 = 0.2;  // how deep inside they lie (blocks)
const CRYSTAL_LAVA_DOWN: f32 = 0.12;  // blocks a second down the sides
const CRYSTAL_LAVA_ACROSS: f32 = 0.05; // blocks a second across the tops
const CRYSTAL_LAVA_SEEN: f32 = 0.5;   // how solid the veins look (1 = hide what is behind)
const CRYSTAL_LAVA_GLOW: f32 = 1.0;   // how bright it shines, lava's own glow times this

fn crystal_lava(in: VOut, n: vec3<f32>) -> vec4<f32> {
    let t = g.cam_pos.w;
    // the veins lie a little way inside: where the eye's ray reaches that
    // deep, so they slide under the face as the eye moves
    let ray = normalize(in.wpos - g.cam_pos.xyz);
    let p = in.wpos + ray * (CRYSTAL_LAVA_DEPTH / max(abs(dot(ray, n)), 0.35));
    // the face's texel grid in the world, how far the lava has moved along
    // it, and a vein's size in texels: long down the sides, round on top
    var q = vec2<f32>(p.x + p.z, -p.y);
    var flow = vec2<f32>(0.0, CRYSTAL_LAVA_DOWN * t);
    var cell = vec2<f32>(2.0, 7.0);
    if (abs(n.y) > 0.7) {
        q = p.xz;
        flow = vec2<f32>(0.8, 0.6) * CRYSTAL_LAVA_ACROSS * t;
        cell = vec2<f32>(4.0, 4.0);
    }
    let src = (floor(q * 16.0) + 0.5) / 16.0 - flow;
    let v = vnoise(src * 16.0 / cell);
    let a = smoothstep(1.0 - CRYSTAL_LAVA - 0.03, 1.0 - CRYSTAL_LAVA + 0.03, v);
    // as hot as lava itself, breathing with it
    let c = lava_texel(src).rgb;
    var rgb = (c * (HOT_GLOW + HOT_PULSE * breathing()) + c * c * HOT_WHITE) * CRYSTAL_LAVA_GLOW;
    if (g.params.w > 0.5) {
        rgb = distance_fog(rgb, in.wpos);
    }
    return vec4<f32>(rgb, a);
}

// Ice: how far it smears what is behind it (pixels at 720p), and how much
// of its own colour lies over that. Where it meets open water it thins out:
// over ICE_MELT blocks from that edge more and more of its texels are water
// (ICE_WATER, the water's own blue, with ICE_FLECK the odd light fleck).
const ICE_DISSOLVE: bool = false;
const ICE_BLUR: f32 = 3.0;
const ICE_FROST: f32 = 0.68;
const ICE_MELT: f32 = 0.8;
const ICE_WATER: vec3<f32> = vec3<f32>(0.07, 0.42, 0.98);
const ICE_FLECK: vec3<f32> = vec3<f32>(0.45, 0.68, 1.0);

// How far (blocks) a spot on an ice block's top is from open water beside
// the block: the mesher marks which of its eight neighbours are water in
// ao's bits 16..23 (W E N S, then NW NE SW SE).
fn ice_edge(in: VOut) -> f32 {
    let m = (in.ao >> 16u) & 255u;
    if (m == 0u) {
        return 9.0;
    }
    // (by the texel, so the edge breaks up in whole pixels)
    let f = (floor(fract(in.wpos.xz) * 16.0) + 0.5) / 16.0;
    var d = 9.0;
    if ((m & 1u) != 0u) { d = min(d, f.x); }
    if ((m & 2u) != 0u) { d = min(d, 1.0 - f.x); }
    if ((m & 4u) != 0u) { d = min(d, f.y); }
    if ((m & 8u) != 0u) { d = min(d, 1.0 - f.y); }
    if ((m & 16u) != 0u) { d = min(d, length(f)); }
    if ((m & 32u) != 0u) { d = min(d, length(vec2<f32>(1.0 - f.x, f.y))); }
    if ((m & 64u) != 0u) { d = min(d, length(vec2<f32>(f.x, 1.0 - f.y))); }
    if ((m & 128u) != 0u) { d = min(d, length(1.0 - f)); }
    return d;
}

@fragment
fn fs_crystal(in: VOut) -> @location(0) vec4<f32> {
    if (room_hidden(in) || iso_masked(in) || outside_fog_edge(in)) { discard; }
    let n = face_n(in);
    let tx = texel_of(in);
    let c0 = shade(in);
    if ((in.ao >> 24u) == 128u) {
        let c = c0;
        // ice: what is behind it, a little blurred and frosted with its own
        // pale blue
        let own = lit(in, vec4<f32>(c.rgb, 1.0), n, tx, false).rgb;
        let size = vec2<f32>(textureDimensions(behind));
        let uv = in.clip.xy / size;
        let b = ICE_BLUR * size.y / 720.0 / size;
        var sum = behind_at(uv) * 2.0;
        for (var k = 0; k < 8; k = k + 1) {
            let a = f32(k) * 0.7853982;
            let d = vec2<f32>(cos(a), sin(a)) * b;
            sum = sum + behind_at(uv + d) + behind_at(uv + d * 0.5);
        }
        var ice = mix(sum / 18.0, own, ICE_FROST);
        // (the edge that thinned out into water texels is off: the water
        // itself is drawn under the ice now, and shows through it)
        if (ICE_DISSOLVE && ((in.tex >> 16u) & 7u) == 3u) {
            let e = 1.0 - clamp(ice_edge(in) / ICE_MELT, 0.0, 1.0);
            if (e > 0.0) {
                let cell = vec2<i32>(floor(in.wpos.xz * 16.0));
                let h = texel_hash(cell);
                let wet = lit(in, vec4<f32>(mix(ICE_WATER, ICE_FLECK, step(0.9, texel_hash(cell + vec2<i32>(7, 13)))), 1.0), n, tx, false).rgb;
                // all water at the very edge, thinning to none
                ice = mix(ice, wet, step(h, e * e * 1.15) * (0.55 + 0.45 * e));
            }
        }
        return vec4<f32>(ice, 1.0);
    }
    if (c0.a < 0.5) {
        discard;
    }
    // rime crystal (the cold one, told by its blue texels): no lava in it;
    // seen through like the magma one, in the colour of where it lies (its
    // tint, the mesher's). Told by its own texel before any tint (a tinted
    // one is no longer blue), its pale glints too (they were taken for
    // magma's and dotted it with lava)
    var raw = c0;
    if (((in.tex >> 19u) & 2u) == 0u) {
        raw = textureSampleLevel(tiles, samp, in.uv, i32(in.tex & 0x7FFFu), 0.0);
    }
    // (and the heart crystal, told by its pink, more blue than green, which
    // no magma texel is: clear as the rime, no lava in it; `crystals`)
    let rime = max(raw.g, raw.b) > raw.r * 1.1 || (raw.b > raw.g * 1.25 && raw.r > raw.b);
    // (the heart and mana crystals' texels carry alpha 253: tools/crystal_models.py)
    let gem = rime && raw.a > 0.988 && raw.a < 0.994;
    var c = c0;
    // it glows by itself: never darker than its own colour this bright
    // (lit() fogs what it gives, so the glow is fogged the same)
    var shine = c.rgb * CRYSTAL_SELF;
    if (g.params.w > 0.5) {
        shine = distance_fog(shine, in.wpos);
    }
    let own = max(lit(in, c, n, tx, false).rgb, shine);
    let size = vec2<f32>(textureDimensions(behind));
    let px = size.y / 720.0;
    let t = g.cam_pos.w;
    let p = in.wpos;
    // the grain: one value per sixteenth of a block, so it sits on the crystal
    let cell = floor(p.xz * 16.0) + floor(p.yy * 16.0) * vec2<f32>(0.37, 1.91);
    let grain = fract(sin(dot(cell, vec2<f32>(127.1, 311.7))) * 43758.5453);
    let ra = sin(p.x * 3.7 + p.z * 2.1 + p.y * 1.3 + t * (0.55 + CRYSTAL_FLOW));
    let rb = cos(p.z * 4.1 - p.x * 1.8 + p.y * 1.7 + t * (0.41 + CRYSTAL_FLOW * 0.7));
    let shift = vec2<f32>(ra + grain - 0.5, rb + grain - 0.5) * CRYSTAL_DISTORT * px / size;
    let uv = in.clip.xy / size + shift;
    // what's behind, blurred: four more taps round it
    let b = (1.25 + CRYSTAL_FROST * 2.75) * px / size;
    var seen = behind_at(uv);
    let smeared = seen + behind_at(uv + vec2<f32>(b.x, 0.0)) + behind_at(uv - vec2<f32>(b.x, 0.0)) + behind_at(uv + vec2<f32>(0.0, b.y)) + behind_at(uv - vec2<f32>(0.0, b.y));
    seen = mix(seen, smeared * 0.2, CRYSTAL_FROST);
    // and hazed towards gray
    let haze = dot(seen, vec3<f32>(0.299, 0.587, 0.114));
    seen = mix(seen, vec3<f32>(haze), CRYSTAL_FROST * 0.16);
    let glass = seen * (CRYSTAL_CLEAR + CRYSTAL_STAIN * own);
    let tint = own * (1.0 + (0.10 + grain * 0.10) * CRYSTAL_FROST);
    // it glows: where what's behind is dark, its own colour shows the more
    let dark = 1.0 - smoothstep(0.05, 0.5, haze);
    var k = CRYSTAL_TINT + (1.0 - CRYSTAL_TINT) * CRYSTAL_GLOW * dark;
    var glass_k = glass;
    if (rime) {
        // clear: its darker texels let what is behind through, lightly
        // stained; its bright facets and glints stand out on it, texel by
        // texel (no smooth wash of its own colour over all of it)
        let lr = dot(raw.rgb, vec3<f32>(0.299, 0.587, 0.114));
        let facet = step(RIME_FACET, lr + grain * 0.06);
        glass_k = seen * (RIME_CLEAR + RIME_STAIN * own);
        k = mix(RIME_TINT, RIME_FACET_K, facet) + RIME_GLOW * dark * (1.0 - facet);
        if (gem) {
            let pale = smoothstep(GEM_PALE.x, GEM_PALE.y, min(raw.r, min(raw.g, raw.b)));
            glass_k = seen * GEM_CLEAR + own * GEM_SHEEN * pale;
            k = mix(GEM_BODY, GEM_GLINT, pale) + GEM_GLOW * dark * (1.0 - pale);
        }
    }
    var lava = crystal_lava(in, n);
    // (the lava in it is seen through too)
    lava.a = lava.a * CRYSTAL_LAVA_SEEN;
    if (rime) {
        lava.a = 0.0;
    }
    return vec4<f32>(mix(mix(glass_k, tint, k), lava.rgb, lava.a), 1.0);
}

// Flame billboards and other full-bright sprites: texture only, fogged.
@fragment
fn fs_glow(in: VOut) -> @location(0) vec4<f32> {
    if (room_hidden(in) || iso_masked(in) || outside_fog_edge(in)) { discard; }
    let c = shade(in);
    if (c.a < 0.5) {
        discard;
    }
    var rgb = c.rgb;
    if (g.params.w > 0.5) {
        rgb = distance_fog(rgb, in.wpos);
    }
    return vec4<f32>(rgb, 1.0);
}

// Sea life far back in the haze (undersea.rs): kelp and seagrass standing
// past where the world fades out, so nothing real shows behind them. They
// are the haze's own colour, darker where the sprite is darker, fading
// further into it the further off they stand: from FAR_NEAR to FAR_END
// blocks, from this share of haze to that. FAR_TONE: how much of the
// sprite's own colour (lit by the water's light) shows through.
const FAR_NEAR: f32 = 48.0;
const FAR_END: f32 = 84.0;
const FAR_HAZE: vec2<f32> = vec2<f32>(0.42, 0.72);
const FAR_TONE: f32 = 2.0;

@fragment
fn fs_far(in: VOut) -> @location(0) vec4<f32> {
    if (outside_room(in.wpos) || (g.portal_fade.w > 0.0 && outside_fog_edge(in))) { discard; }
    let c = shade(in);
    if (c.a < 0.5) {
        discard;
    }
    let d = length(in.wpos.xz - g.cam_pos.xz);
    let haze = mix(FAR_HAZE.x, FAR_HAZE.y, smoothstep(FAR_NEAR, FAR_END, d));
    let fog = g.fog_color.rgb;
    return vec4<f32>(mix(c.rgb * fog * FAR_TONE, fog, haze), 1.0);
}

// Portals (portals.rs) and the pixel-art blobs (monsters.rs: the slime and
// the ghost) share this pipeline. `tex` & 7: 0 a portal's face, a starry deep
// seen through it, its layers sliding over one another as you move (light.x
// its colour, rgba8; ao the face's shade); 1 the view through (the world
// drawn from the far portal, in `portal_view`; not used now); 2 a portal's
// sides, solid colour like a block's; 4 a blob (see `blob`).
@group(1) @binding(0) var portal_view: texture_2d<f32>;
// Ripples on portals' faces, where things went through (portals.rs):
// `at` is where (xyz) and how many seconds ago (w; under 0: none), `more.x`
// how big the thing was (blocks).
struct Ripples {
    at: array<vec4<f32>, 16>,
    more: array<vec4<f32>, 16>,
};
@group(1) @binding(1) var<uniform> ripples: Ripples;
const RIPPLE_LIFE: f32 = 1.1;      // seconds (portals.rs: RIPPLE_LIFE)
const RIPPLE_SHIFT: f32 = 0.085;    // how far a ring bends what is seen: blocks on the face, for a thing a block big
const RIPPLE_GLINT: f32 = 0.55;     // how bright the crest of a ring is

// The ripples at a place on a portal's face: xy the way what is seen
// through is pushed there (blocks, across the face and up it), z how
// bright the crest of a ring is there. `d` is the place from the portal's
// middle `c` (on its pixel grid), `tx` the way across its face.
fn ripple_at(c: vec3<f32>, tx: vec3<f32>, n: vec3<f32>, pc: vec2<f32>) -> vec3<f32> {
    var out = vec3<f32>(0.0);
    for (var i = 0; i < 16; i = i + 1) {
        let r = ripples.at[i];
        if (r.w < 0.0 || r.w >= RIPPLE_LIFE) {
            continue;
        }
        let o = r.xyz - c;
        // (another portal's)
        if (abs(dot(o, n)) > 0.6 || dot(o, o) > 16.0) {
            continue;
        }
        let size = ripples.more[i].x;
        let k = r.w / RIPPLE_LIFE;
        let v = pc - vec2<f32>(dot(o, tx), o.y);
        let dist = length(v);
        // the rings run out to a reach set by the thing's size, quick at
        // first and slowing, and die away as they go
        let reach = 0.25 + 0.85 * size;
        let front = reach * (1.0 - (1.0 - k) * (1.0 - k));
        let wave = 0.10 + 0.07 * size;
        let x = (dist - front) / wave;
        let env = exp(-x * x * 0.22) * (1.0 - k) * (1.0 - k) * step(dist, front + wave * 1.5);
        let w = sin(x * 3.14159) * env;
        let dir = v / max(dist, 0.02);
        out = out + vec3<f32>(dir * w * min(size, 3.0), step(0.35, w) * (0.5 + 0.5 * step(0.75, w)) * env * (0.45 + 0.55 * min(size, 2.0) / 2.0));
    }
    return out;
}

fn hash3(p: vec3<f32>) -> f32 {
    return fract(sin(dot(p, vec3<f32>(12.9898, 78.233, 37.719))) * 43758.5453);
}

// Smooth noise over space (0..1), on `hash3`'s lattice.
fn vnoise3(p: vec3<f32>) -> f32 {
    let i = floor(p);
    let f = p - i;
    let u = f * f * (vec3<f32>(3.0) - 2.0 * f);
    let x0 = mix(hash3(i), hash3(i + vec3<f32>(1.0, 0.0, 0.0)), u.x);
    let x1 = mix(hash3(i + vec3<f32>(0.0, 1.0, 0.0)), hash3(i + vec3<f32>(1.0, 1.0, 0.0)), u.x);
    let x2 = mix(hash3(i + vec3<f32>(0.0, 0.0, 1.0)), hash3(i + vec3<f32>(1.0, 0.0, 1.0)), u.x);
    let x3 = mix(hash3(i + vec3<f32>(0.0, 1.0, 1.0)), hash3(i + vec3<f32>(1.0, 1.0, 1.0)), u.x);
    return mix(mix(x0, x1, u.y), mix(x2, x3, u.y), u.z);
}

fn hue_rgb(h: f32, s: f32, v: f32) -> vec3<f32> {
    let k = fract(vec3<f32>(h) + vec3<f32>(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - vec3<f32>(3.0);
    return v * mix(vec3<f32>(1.0), clamp(abs(k) - vec3<f32>(1.0), vec3<f32>(0.0), vec3<f32>(1.0)), s);
}

// The one coral's colour (plants.rs `coral_hue`, the same sum): a hue by
// where the texel is in the world (whole pixels, so it steps as the
// texture does), from a slow noise over ~13 blocks run round the rainbow
// almost twice, with a quicker one over ~4 to break it up. The texel's own
// brightness and saturation stay (lifted a little, so the colours sing);
// out of the water (MARK_CORAL_DRY), a pale grey of that brightness.
const CORAL_SAT: f32 = 1.2;
const CORAL_VAL: f32 = 1.04;
const CORAL_FAN_VAL: f32 = 1.3;
fn coral_colour(in: VOut, c: vec4<f32>) -> vec4<f32> {
    let hi = max(c.r, max(c.g, c.b));
    let lo = min(c.r, min(c.g, c.b));
    let sat = select(0.0, (hi - lo) / hi, hi > 0.001);
    if ((in.light.y & 0x1000000u) != 0u) {
        let grey = 0.25 + hi * 0.62;
        return vec4<f32>(vec3<f32>(grey * 0.98, grey, grey * 1.01), c.a);
    }
    let wp = (floor((in.wpos - g.shift.xyz) * 16.0) + 0.5) / 16.0;
    let h = fract(vnoise3(wp / 13.0) * 1.8 + vnoise3(wp / 4.5 + vec3<f32>(17.3)) * 0.35 + 0.08);
    // (its fans, drawn off the atlas, a little lighter, so they read
    // against the block they grow from)
    let fan = (in.tex & 0x100000u) != 0u;
    let v = hi * select(CORAL_VAL, CORAL_FAN_VAL, fan);
    return vec4<f32>(hue_rgb(h, clamp(sat * CORAL_SAT, 0.35, select(0.8, 0.7, fan)), min(v, 1.0)), c.a);
}

// The deep behind a portal's face: GALAXY_LAYERS sheets of stars and dust,
// each a little further in, so they slide over one another as the eye
// moves. Everything sits on the portal's own pixel grid (16 to a block).
const GALAXY_LAYERS: i32 = 5;
const GALAXY_NEAR: f32 = 0.5;    // how far in the first sheet lies (blocks)
const GALAXY_STEP: f32 = 1.3;    // and each one after it
const GALAXY_STARS: f32 = 0.022; // the share of a sheet's pixels that are stars
const GALAXY_DUST: f32 = 1.0;    // how bright the dust clouds are

const PORTAL_RIPPLE: f32 = 1.4;   // how far (pixels) the water shifts what's behind it
// A portal's outline and sides: the ghost's dark purple.
const PORTAL_LINE: vec3<f32> = vec3<f32>(0.34, 0.15, 0.56);

fn galaxy(in: VOut, n: vec3<f32>, tint: vec3<f32>) -> vec3<f32> {
    let t = g.cam_pos.w;
    let ray = normalize(in.rel);
    // across the face and up it
    let tx = normalize(cross(vec3<f32>(0.0, 1.0, 0.0), n) + vec3<f32>(1e-5, 0.0, 0.0));
    var base = vec2<f32>(dot(in.wpos, tx), in.wpos.y);
    // seen through water: each row of pixels shifts a little, in waves
    // that run up it
    base.x = base.x + floor(sin(floor(base.y * 16.0) * 0.42 - t * 2.2) * PORTAL_RIPPLE + 0.5) / 16.0;
    let slope = vec2<f32>(dot(ray, tx), ray.y) / max(abs(dot(ray, n)), 0.25);
    // the dark between: a deep blue-violet with a little of its colour
    var rgb = vec3<f32>(0.020, 0.016, 0.050) + tint * 0.035;
    for (var k = GALAXY_LAYERS - 1; k >= 0; k = k - 1) {
        let kf = f32(k);
        let depth = GALAXY_NEAR + kf * GALAXY_STEP;
        // each sheet drifts its own slow way
        let drift = vec2<f32>(cos(kf * 2.4), sin(kf * 2.4)) * t * 0.012 * (1.0 + kf * 0.3);
        let q = base + slope * depth + drift + vec2<f32>(kf * 7.31, kf * 3.17);
        let cell = floor(q * 16.0);
        // dust: soft clouds in flat steps, in its colour and a cousin of it
        let d = vnoise(cell / (9.0 + kf * 3.0) + vec2<f32>(kf * 5.0, t * 0.02));
        let band = floor(clamp((d - 0.52) * 7.0, 0.0, 3.0));
        let hue = mix(tint, tint.zxy, 0.5 * step(0.5, fract(kf * 0.5)));
        rgb = rgb + hue * band * 0.045 * GALAXY_DUST / (1.0 + kf * 0.35);
        // stars: a pixel each, the near ones brighter, each twinkling in steps
        let h = hash2(cell + vec2<f32>(kf * 19.0, kf * 7.0));
        if (h > 1.0 - GALAXY_STARS) {
            let hh = fract(h * 517.3);
            let tw = 0.65 + 0.35 * step(0.5, fract(hh * 7.0 + floor(t * (1.5 + hh * 2.0)) * 0.37));
            let sc = mix(vec3<f32>(1.0), mix(tint, vec3<f32>(1.0, 0.92, 0.7), step(0.5, hh)), 0.55);
            rgb = max(rgb, sc * tw * (1.0 - kf * 0.14) * (0.45 + 0.55 * hh));
        }
    }
    return rgb;
}

// --- pixel-art blobs -------------------------------------------------------
// A blob is a flat card turned to the camera and drawn a pixel at a time, 16
// to a block: `uv` is the place on the card in pixels (0,0 its middle, or the
// middle of a slime's foot; y up). tex bits 3..4 its kind (0 slime, 1 ghost,
// 2 a plain ball: the beads of the ghost's arm); bit 5 a dark outline a pixel
// wide round it; bit 6 hurt; bit 7 its eyes shut; bit 8 its mouth open; bits
// 9..14 its own number. light.x how solid it is (0..255: it thins out pixel
// by pixel); light.y, light.z its radii in pixels (f32 bits); light.w the
// light it stands in (sky|r|g|b nibbles), where its eyes sit across it (bits
// 16..23, 128 the middle) and bit 24: it faces you. ao: its own clock (f32).
// The lava monster's face: cross brows over its eyes; fangs in its mouth.
const LAVA_BROWS: bool = false;
const LAVA_FANGS: bool = false;

fn blob_in(p: vec2<f32>, kind: u32, r: vec2<f32>, t: f32, s: f32, arm: vec2<f32>) -> bool {
    let q = p / r;
    if (kind == 2u) {
        return dot(q, q) < 1.0;
    }
    if (kind == 3u) {
        // the lava monster: a mound fat at the foot and round on top,
        // `arm.y` pixels of it under the lava (the card's own y = 0)
        if (p.y < 0.0) {
            return false;
        }
        let k = (p.y + arm.y) / r.y;
        if (k >= 1.0) {
            return false;
        }
        let wob = 1.0 + 0.05 * sin(k * 7.0 - t * 2.4 + s);
        return abs(p.x) < r.x * (0.72 + 0.28 * (1.0 - k)) * sqrt(1.0 - k * k * k) * wob;
    }
    let th = atan2(q.y, q.x);
    if (kind == 0u) {
        // a soft block of jelly sitting on the ground, r.x to each side and
        // r.y tall, its edge swelling and sinking; rolling, it turns over
        // (`arm.x`: how far round, clockwise) and its corners come round
        if (p.y < 0.0) {
            return false;
        }
        let v = vec2<f32>(q.x, q.y * 2.0 - 1.0);
        let ca = cos(arm.x);
        let sa = sin(arm.x);
        let u = abs(vec2<f32>(v.x * ca - v.y * sa, v.x * sa + v.y * ca));
        let w = 1.0 + 0.05 * sin(th * 3.0 + t * 2.2 + s) + 0.035 * sin(th * 5.0 - t * 1.7 + s * 2.0);
        // heavy at the foot: it sags a little wider there
        let foot = 1.0 + 0.10 * clamp(1.0 - q.y * 3.0, 0.0, 1.0);
        return u.x * u.x * u.x + u.y * u.y * u.y < w * w * w * foot;
    }
    // the ghost reaching: the whole of it stretches out to its hand, thick
    // where it leaves the body and thinning to a lump at the end
    let al = length(arm);
    if (al > 1.0) {
        let k = clamp(dot(p, arm) / (al * al), 0.0, 1.0);
        let d = p - arm * k;
        let rr = mix(min(r.x, r.y) * 0.82, r.x * 0.36, k * k) * (1.0 + 0.06 * sin(k * 9.0 - t * 5.0 + s));
        if (dot(d, d) < rr * rr) {
            return true;
        }
        let hd = p - arm;
        let hr = r.x * 0.46;
        if (dot(hd, hd) < hr * hr) {
            return true;
        }
    }
    // the ghost: a round body, and a wisp of a tail swaying under it
    let w = 1.0 + 0.05 * sin(th * 3.0 + t * 1.6 + s) + 0.035 * sin(th * 5.0 - t * 2.3 + s);
    if (dot(q, q) < w * w) {
        return true;
    }
    let sway = sin(t * 1.3 + s);
    let a = p - vec2<f32>(sway * 0.22 * r.x, -0.92 * r.y);
    let ra = 0.46 * r.x;
    if (dot(a, a) < ra * ra) {
        return true;
    }
    let b = p - vec2<f32>(sin(t * 1.3 + s - 0.9) * 0.42 * r.x, -1.34 * r.y);
    let rb = 0.24 * r.x;
    return dot(b, b) < rb * rb;
}

fn bayer4(p: vec2<i32>) -> f32 {
    let x = p.x & 3;
    let y = p.y & 3;
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    return (m[x + y * 4] + 0.5) / 16.0;
}

fn blob(in: VOut) -> vec4<f32> {
    let kind = (in.tex >> 3u) & 3u;
    let outline = (in.tex & 32u) != 0u;
    let hurt = (in.tex & 64u) != 0u;
    let shut = (in.tex & 128u) != 0u;
    let mouth = (in.tex & 256u) != 0u;
    let s = f32((in.tex >> 9u) & 63u);
    let solid = f32(in.light.x & 255u) / 255.0;
    let r = vec2<f32>(bitcast<f32>(in.light.y), bitcast<f32>(in.light.z));
    let t = bitcast<f32>(in.ao);
    let cell = floor(in.uv);
    let p = cell + 0.5;
    let ip = vec2<i32>(cell);
    // where its hand is, in pixels from its middle (12 bits each, 2048 none)
    var arm = vec2<f32>(f32((in.light.x >> 8u) & 4095u), f32((in.light.x >> 20u) & 4095u)) - 2048.0;
    // the slime: its core and a bubble inside it (each -1..1 across and up
    // its body, six bits a number), and how far round it has rolled
    var core = vec2<f32>(0.0);
    var bub = vec2<f32>(0.0);
    if (kind == 0u) {
        let w = in.light.x >> 8u;
        core = vec2<f32>(f32(w & 63u), f32((w >> 6u) & 63u)) / 31.5 - 1.0;
        bub = vec2<f32>(f32((w >> 12u) & 63u), f32((w >> 18u) & 63u)) / 31.5 - 1.0;
        arm = vec2<f32>((f32((in.light.w >> 16u) & 255u) - 128.0) / 127.0 * 1.5707963, 0.0);
    }
    let inside = blob_in(p, kind, r, t, s, arm);
    if (kind == 3u && p.y < 0.0) {
        discard;
    }
    var edge = false;
    if (!inside) {
        edge = outline && (blob_in(p + vec2<f32>(1.0, 0.0), kind, r, t, s, arm) || blob_in(p - vec2<f32>(1.0, 0.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(0.0, 1.0), kind, r, t, s, arm) || blob_in(p - vec2<f32>(0.0, 1.0), kind, r, t, s, arm));
        // the lava monster's line is two pixels thick
        if (!edge && outline && kind == 3u) {
            edge = blob_in(p + vec2<f32>(2.0, 0.0), kind, r, t, s, arm) || blob_in(p - vec2<f32>(2.0, 0.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(0.0, 2.0), kind, r, t, s, arm) || blob_in(p - vec2<f32>(0.0, 2.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(1.0, 1.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(-1.0, 1.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(1.0, -1.0), kind, r, t, s, arm) || blob_in(p + vec2<f32>(-1.0, -1.0), kind, r, t, s, arm);
        }
        if (!edge) {
            discard;
        }
    }
    // thinning out: its pixels go one at a time
    if (solid < 0.999 && bayer4(ip) > solid) {
        discard;
    }
    // its colours: light, body, shade, deep, outline, eye
    var c_hi = vec3<f32>(0.776, 0.969, 0.659);
    var c_mid = vec3<f32>(0.561, 0.878, 0.431);
    var c_low = vec3<f32>(0.373, 0.749, 0.290);
    var c_deep = vec3<f32>(0.247, 0.569, 0.204);
    var c_line = vec3<f32>(0.10, 0.26, 0.11);
    var c_eye = vec3<f32>(0.059, 0.149, 0.067);
    if (kind != 0u) {
        // the ghost: black, a dark purple line round it, and eyes and a
        // mouth that glow
        c_hi = vec3<f32>(0.150, 0.120, 0.215);
        c_mid = vec3<f32>(0.075, 0.062, 0.105);
        c_low = vec3<f32>(0.045, 0.036, 0.066);
        c_deep = vec3<f32>(0.022, 0.018, 0.034);
        c_line = vec3<f32>(0.34, 0.15, 0.56);
        c_eye = vec3<f32>(0.90, 0.80, 1.0);
    }
    var mcol = vec3<f32>(0.62, 0.36, 0.86);
    var pupil = vec3<f32>(0.30, 0.10, 0.50);
    if (kind == 3u) {
        // the lava monster: dark rock, shaded like the rest; its line
        // is the lava block's own texture, pixel for pixel, sliding
        // slowly down it; eyes and mouth glow
        c_hi = vec3<f32>(1.0, 0.50, 0.30);
        c_mid = vec3<f32>(0.97, 0.30, 0.16);
        c_low = vec3<f32>(0.85, 0.19, 0.10);
        c_deep = vec3<f32>(0.68, 0.11, 0.07);
        c_line = textureSampleLevel(tiles, samp, fract((p + vec2<f32>(0.0, floor(t * 3.0))) / 16.0), i32((in.tex >> 21u) & 0x7FFu), 0.0).rgb;
        c_eye = vec3<f32>(0.10, 0.03, 0.02);
        mcol = vec3<f32>(0.10, 0.03, 0.02);
        pupil = vec3<f32>(1.0, 0.90, 0.45);
    }
    var col: vec3<f32>;
    // (a pixel that shines by itself, whatever the light)
    var shines = false;
    if (edge) {
        col = c_line;
        shines = kind == 3u;
    } else {
        // lit from up and to the left, in flat steps with a dithered edge
        var q = p / r;
        if (kind == 0u) {
            q.y = q.y * 2.0 - 1.0;
        }
        if (kind == 3u) {
            q.y = (p.y + arm.y) / r.y * 2.0 - 0.9;
        }
        let d = dot(q, vec2<f32>(-0.55, 0.83)) + (bayer2(ip) - 0.5) * 0.16;
        col = c_mid;
        if (d > 0.5) {
            col = c_hi;
        } else if (d < -0.62) {
            col = c_deep;
        } else if (d < -0.18) {
            col = c_low;
        }
        // a glint
        let gl = (q - vec2<f32>(-0.36, 0.48)) * r;
        if (kind != 2u && kind != 3u && max(abs(gl.x), abs(gl.y)) < max(1.0, r.x * 0.09)) {
            col = select(c_hi * 1.5, vec3<f32>(1.0), kind == 0u);
        }
        if (kind == 0u) {
            // its core, dark and heavy, and a bubble or two: they tumble
            // round inside it as it rolls
            let mid = vec2<f32>(0.0, r.y * 0.5);
            let half = vec2<f32>(r.x, r.y * 0.5);
            let nc = p - (mid + core * half);
            let nr = r.x * 0.34;
            if (dot(nc, nc) < nr * nr) {
                col = select(c_deep, vec3<f32>(0.184, 0.478, 0.173), nc.y < nr * 0.2);
            }
            let bc = floor(mid + bub * half) + 0.5;
            let bd = abs(p - bc);
            if (max(bd.x, bd.y) < 1.1 && bd.x + bd.y < 1.6) {
                col = c_hi;
            }
            let b2 = abs(p - (floor(mid - bub.yx * half * 0.8) + 0.5));
            if (max(b2.x, b2.y) < 0.6) {
                col = c_hi;
            }
            // and the shade where it meets the ground
            if (p.y < 1.0) {
                col = c_deep;
            }
        }
        // its face
        let facing = ((in.light.w >> 24u) & 1u) != 0u;
        if (kind != 2u && facing) {
            let ex = floor((f32((in.light.w >> 16u) & 255u) - 128.0) / 127.0 * r.x * 0.5);
            let ew = max(1.0, floor(r.x / 5.5));
            let eh = select(ew + 1.0, 1.0, shut);
            let gap = max(1.0, floor(r.x * 0.2));
            let ey = floor(select(r.y * 0.12, r.y * 0.42, kind == 0u));
            let lx = cell.x - ex;
            let ly = cell.y - ey;
            let in_l = lx >= -gap - ew && lx < -gap;
            let in_r = lx >= gap && lx < gap + ew;
            if (kind == 0u) {
                // (the slime has no eyes)
            } else if (kind == 3u) {
                // the lava monster: big white eyes, three pixels wide and
                // four tall, near the top of it (so they're the first
                // thing out of the lava), a black pupil on the side it
                // looks, cross black brows slanting down to the middle,
                // and two white fangs under a dark line of a mouth, that
                // gapes open when it spits
                let lk = (f32((in.light.w >> 16u) & 255u) - 128.0) / 127.0;
                let fx = cell.x - clamp(floor(lk * 3.0 + 0.5), -2.0, 2.0);
                let yy = cell.y + arm.y;
                let ebot = floor(r.y) - 10.0;
                let fy = yy - ebot;
                let dark = vec3<f32>(0.10, 0.03, 0.02);
                let white = vec3<f32>(1.0, 0.97, 0.90);
                let e_l = fx >= -4.0 && fx < -1.0;
                let e_r = fx >= 1.0 && fx < 4.0;
                // (0 at an eye's inner edge .. 2 at its outer)
                let ci = select(fx - 1.0, -2.0 - fx, e_l);
                if (e_l || e_r) {
                    if (shut) {
                        if (fy == 1.0) {
                            col = dark;
                        }
                    } else if (fy >= 0.0 && fy < 4.0 && !(arm.x > 0.0 && ((ci == 0.0 && fy >= 2.0) || (ci == 1.0 && fy == 3.0)))) {
                        // (its lids come down over the middle when it's
                        // about to spit: a glare)
                        col = white;
                        let side = select(0.0, 2.0, (lk > 0.0) == e_r);
                        if (ci == select(side, 1.0, abs(lk) < 0.12) && fy >= 1.0 && fy < 3.0) {
                            col = dark;
                        }
                    }
                }
                // brows: low over the middle, up and out past the eyes
                let bi = select(fx - 1.0, -2.0 - fx, fx < 0.0);
                let by = fy - (3.0 + floor((bi + 1.0) / 2.0));
                if (LAVA_BROWS && bi >= 0.0 && bi <= 3.0 && (by == 0.0 || by == 1.0)) {
                    col = dark;
                }
                // mouth and fangs
                let my = ebot - 1.0 - yy;
                let ax = abs(fx + 0.5);
                // (arm.x: 0 shut, 1 wide open drawing breath, 2 blowing)
                if (arm.x == 1.0) {
                    // (a roar: arched over the top, wide and flat along the bottom)
                    if (my >= 0.0 && my < 6.0 && ax < min(2.0 + my, 4.0)) {
                        col = dark;
                    }
                } else if (arm.x == 2.0) {
                    // a small round mouth, the fire coming up its throat
                    if (my >= 1.0 && my < 5.0 && ax < 2.0 && !(ax > 1.0 && (my == 1.0 || my == 4.0))) {
                        col = dark;
                        if (ax < 1.0 && my >= 2.0 && my < 4.0) {
                            col = vec3<f32>(1.0, 0.86, 0.36);
                        }
                    }
                } else if (my == 0.0 && ax < 3.0) {
                    col = dark;
                }
                if (LAVA_FANGS && arm.x != 2.0 && ((my >= 1.0 && my <= 2.0 && ax > 1.0 && ax < 3.0) || (my == 3.0 && ax > 2.0 && ax < 3.0))) {
                    col = white;
                }
            } else {
                // the ghost glares: tall hollow eyes that glow, their tops
                // cut on a steep slant down towards the middle, a slit of
                // a pupil in each and a drip running from under them. No
                // mouth at all, till it comes for you: then its eyes go
                // blank and a great maw of fangs gapes open
                let gw = ew + 2.0;
                let gh = select(select(6.0, 7.0, mouth), 2.0, shut);
                let gl = lx >= -gap - gw && lx < -gap;
                let gr = lx >= gap && lx < gap + gw;
                // how far this column is from the eye's inner edge
                let inner = select(lx - gap, -gap - 1.0 - lx, gl);
                let top = gh - max(3.0 - inner, 0.0);
                if ((gl || gr) && ly >= 0.0 && ly < top) {
                    col = c_eye;
                    shines = true;
                    if (!shut && !mouth && inner == 1.0 && ly >= 1.0 && ly <= 3.0) {
                        col = pupil;
                    }
                }
                // the brow's shadow over each eye
                if ((gl || gr) && ly == top && inner <= 2.0) {
                    col = c_deep;
                }
                // the drip under each
                if ((gl || gr) && inner == 2.0 && ly < 0.0 && ly >= -2.0 - step(0.0, sin(t * 1.7 + s + lx))) {
                    col = mcol;
                    shines = true;
                }
                if (mouth) {
                    // a howl: one tall glowing hole, round at the top
                    // and the bottom, two fangs hanging into it
                    let my = -(ly + 2.0);
                    let ax = abs(lx + 0.5);
                    let mw = gap + 1.0 - select(0.0, 1.0, my == 1.0 || my == 7.0);
                    if (my >= 1.0 && my <= 7.0 && ax < mw) {
                        col = c_eye;
                        shines = true;
                        if (my <= 2.0 && ax > 1.0 && ax < 2.0) {
                            col = c_deep;
                            shines = false;
                        }
                    }
                }
            }
        }
    }
    // the light it stands in (the ghost glows a little by itself)
    let lw = in.light.w & 0xFFFFu;
    let sky = max(f32((lw >> 12u) & 15u) - g.fog.z, 0.0);
    let blk = max(vec3<f32>(f32((lw >> 8u) & 15u), f32((lw >> 4u) & 15u), f32(lw & 15u)), vec3<f32>(14.0 * g.extra.x));
    let day = clamp(g.sky_color.b, 0.0, 1.0);
    let tint = mix(mix(vec3<f32>(0.82, 0.87, 1.0), vec3<f32>(1.0), day), vec3<f32>(1.0, 0.85, 0.72), g.sunrise.a * 0.7);
    var b = brighten(max(curve(vec3<f32>(sky)) * tint, curve(blk)), g.params.z);
    if (kind != 0u) {
        b = max(b, vec3<f32>(0.62, 0.62, 0.72));
    }
    var rgb = col * b;
    if (shines || kind == 3u) {
        rgb = col;
    }
    if (hurt) {
        rgb = vec3<f32>(rgb.r * 0.6 + 0.4 * b.r, rgb.g * 0.45, rgb.b * 0.45);
    }
    if (g.params.w > 0.5) {
        rgb = distance_fog(rgb, in.wpos);
    }
    return vec4<f32>(rgb, 1.0);
}

// A portal's window, a place on it: across and up from its middle, in
// radii, on its own pixel grid (16 to a block). The mesher sends its middle
// in light.yzw (f32 bits) and its radii in ao (bits 8..15 across, 16..23
// up, 64ths of a block).
fn portal_at(in: VOut, n: vec3<f32>) -> vec2<f32> {
    let tx = normalize(cross(vec3<f32>(0.0, 1.0, 0.0), n) + vec3<f32>(1e-5, 0.0, 0.0));
    let c = vec3<f32>(bitcast<f32>(in.light.y), bitcast<f32>(in.light.z), bitcast<f32>(in.light.w));
    let d = in.wpos - c;
    var q = vec2<f32>(dot(d, tx), d.y);
    // (a Portal Wand's portal lying flat on a floor or a ceiling: across
    // is along x, up along z, and its radii are sent so: portalwand.rs)
    if (abs(n.y) > 0.5) {
        q = vec2<f32>(d.x, d.z);
    }
    let pc = (floor(q * 16.0) + 0.5) / 16.0;

    let rad = vec2<f32>(f32((in.ao >> 8u) & 255u), f32((in.ao >> 16u) & 255u)) / 64.0;
    return pc / max(rad, vec2<f32>(0.04));
}

// How strongly a portal's swirls show over the far side seen through it.
const PORTAL_VIEW_SWIRL: f32 = 0.10;
// The far side's pixels: this many screen pixels each at least, and no
// more of them than this many rows to the screen.
const PORTAL_VIEW_PX: f32 = 2.0;
const PORTAL_VIEW_ROWS: f32 = 300.0;
const VORTEX_SHEETS: i32 = 4;
const VORTEX_SPIN: f32 = 0.26;   // how fast the stars wheel (faster toward the middle)
const VORTEX_STARS: f32 = 0.034; // the share of a sheet's pixels that are stars
const VORTEX_ARMS: f32 = 1.0;    // how bright its arms of dust are

// The deep in a portal with nowhere to show: swirls of its colour winding
// in to a bright heart.
fn vortex(tint: vec3<f32>, e: vec2<f32>) -> vec3<f32> {
    return vortex_k(tint, e, 1.0);
}

// (`heart`: how bright its heart is; none over the far side seen through it)
fn vortex_k(tint: vec3<f32>, e: vec2<f32>, heart: f32) -> vec3<f32> {
    let t = g.cam_pos.w;
    let rr = length(e);
    let th = atan2(e.y, e.x);
    var rgb = vec3<f32>(0.016, 0.010, 0.042) + tint * 0.028;
    // swirls, no stars: two broad arms winding in to the middle, fine
    // streaks turning faster between them and a faint drift the other
    // way, all in flat steps on its own pixels
    let lr = log(max(rr, 0.03));
    let ink = tint * 0.75 + tint.zxy * 0.25;
    let near = 1.25 - 0.55 * rr;
    let fade = smoothstep(0.06, 0.30, rr);
    let s1 = sin(th * 2.0 + lr * 5.2 - t * 1.2);
    let s2 = sin(th * 5.0 + lr * 9.5 - t * 1.9 + 1.7);
    let s3 = sin(th * 3.0 - lr * 3.6 + t * 0.6 + 0.9);
    rgb = rgb + ink * (step(0.15, s1) * 0.05 + step(0.55, s1) * 0.07 + step(0.86, s1) * 0.11) * fade * near * VORTEX_ARMS;
    rgb = rgb + ink * (step(0.72, s2) * 0.06 + step(0.93, s2) * 0.13) * fade * near;
    rgb = rgb + ink * step(0.80, s3) * 0.035 * fade;
    // its heart: a small light that breathes, in three flat steps
    let core = 1.0 - smoothstep(0.0, 0.26 + 0.04 * sin(t * 2.1), rr);
    rgb = rgb + mix(tint, vec3<f32>(1.0), 0.55) * floor(core * 3.99) / 3.0 * 0.42 * heart;
    return rgb;
}

// The title's name is written in portal (title.rs): its letters are swirls
// of a portal's deep, each round its own middle, in a bright rim that churns.
// light.x and ao mark it; light.y its colour; light.z 1 for the rim; light.w
// a letter's reach (f32); uv where it is from the letter's middle, in its
// font's pixels.
const LOGO_INK: u32 = 0x10C01A7Eu;
const LOGO_INK_AO: u32 = 0x1060u;
// how many of the swirl's own pixels to a font pixel
const LOGO_INK_PX: f32 = 2.0;

fn logo_ink(in: VOut) -> vec3<f32> {
    let t = g.cam_pos.w;
    let tint = unpack4x8unorm(in.light.y).rgb;
    let pc = (floor(in.uv * LOGO_INK_PX) + 0.5) / LOGO_INK_PX;
    let fl = hash3(vec3<f32>(floor(in.uv * LOGO_INK_PX), floor(t * 6.0) * 0.37 + f32(in.light.z)));
    if (in.light.z == 1u) {
        // the rim: nearly white, flickering a step at a time, a band of
        // brighter light running round it
        let band = step(0.82, sin(atan2(pc.y, pc.x) * 3.0 - t * 2.4 + length(pc) * 0.4));
        return mix(tint, vec3<f32>(1.0), 0.3 + 0.4 * band) * (0.95 + 0.08 * step(0.8, fl));
    }
    let e = pc / max(bitcast<f32>(in.light.w), 0.5);
    let rr = length(e);
    var rgb = vortex(tint, e) * 1.5 + tint * (0.04 + 0.03 * fl);
    // rings of light run out from its middle, one after another
    let ring = fract(t * 0.5 + bitcast<f32>(in.light.w) * 0.07);
    if (abs(rr - ring * 1.1) < 0.05) {
        rgb = rgb + tint * 0.35 * (1.0 - ring);
    }
    return rgb;
}

// The Pebble Cape's wearer (tier_capes.rs mark_void): drawn all over as
// the void's sky (void_skin.wgsl), as the void dimension's sky turns with
// the view, each face a touch darker or lighter by the way it turns. light.x
// and ao (but for its top byte, the face's shade) mark it. A texel of alpha
// VOID_KEEP (the cape's hem) keeps its own colour, lit by its face alone.
const VOID_SKIN: u32 = 0x5EB00F1Du;
const VOID_SKIN_AO: u32 = 0x0B1DFFu;
const VOID_KEEP: f32 = 253.0 / 255.0;

fn void_skin(in: VOut, c: vec4<f32>) -> vec3<f32> {
    let shade = f32(in.ao >> 24u) / 255.0;
    var rgb: vec3<f32>;
    if (abs(c.a - VOID_KEEP) < 0.002) {
        let own = select(textureSampleLevel(tiles, samp, in.uv, i32(in.tex & 0x7FFFu), 0.0),
            textureSampleLevel(atlas, samp, in.uv, 0.0), (in.tex & 0x100000u) != 0u);
        rgb = own.rgb * (0.55 + 0.45 * shade);
    } else {
        // where the middle of the view looks, as sky.wgsl's ray_dir finds it
        let a = g.inv_view_proj * vec4<f32>(0.0, 0.0, 0.0, 1.0);
        let b = g.inv_view_proj * vec4<f32>(0.0, 0.0, 1.0, 1.0);
        let fwd = normalize(a.xyz * b.w - b.xyz * a.w);
        let turn = vec2<f32>(g.water.z, asin(clamp(fwd.y, -1.0, 1.0)));
        let focal = g.sky.z * 0.5 / 0.70021;
        let unit = max(2.0, floor(g.sky.z / 270.0));
        let walk = vec2<f32>(g.cam_pos.x + g.cam_pos.z, g.cam_pos.y);
        rgb = void_skin_face(void_skin_specks(in.clip.xy, unit, focal, g.cam_pos.w, turn, walk), shade);
        // a book world's void wears its colour here too
        if (g.void_ink.w > 0.5) {
            let bright = max(rgb.r, max(rgb.g, rgb.b));
            let dim = min(rgb.r, min(rgb.g, rgb.b)) * 0.5;
            rgb = mix(vec3<f32>(dim) + g.void_ink.rgb * bright * 0.9, vec3<f32>(bright), smoothstep(0.38, 0.9, bright) * 0.28);
        }
    }
    if ((in.tex & (1u << 22u)) != 0u) {
        // hurt: the red flash
        rgb = mix(rgb, vec3<f32>(0.85, 0.1, 0.1), 0.45);
    }
    return rgb;
}

@fragment
fn fs_portal(in: VOut) -> @location(0) vec4<f32> {
    if (outside_room(in.wpos)) { discard; }
    let mode = in.tex & 7u;
    let pictured = mode == 1u || mode == 3u;
    let seen_k = select(0.0, f32((in.ao >> 24u) & 255u) / 255.0, pictured);
    // (derivatives, before anything is discarded)
    let n = face_n(in);
    let wdx = dpdx(in.wpos);
    let wdy = dpdy(in.wpos);
    if (g.portal_fade.w > 0.0 && outside_fog_edge(in)) { discard; }
    if (mode == 4u) {
        return blob(in);
    }
    let lx = unpack4x8unorm(in.light.x);
    let tint = lx.rgb;
    let shade = f32(in.ao & 255u) / 255.0;
    let t = g.cam_pos.w;
    // each of its own pixels flickers a little, a step at a time
    let cell = floor(in.wpos * 8.0 + vec3<f32>(0.01));
    let fl = hash3(cell + vec3<f32>(floor(t * 5.0) * 0.37));
    var rgb: vec3<f32>;
    if (mode >= 2u && !pictured) {
        // its thin rim, its beads and its sparks: their own light
        rgb = tint * (0.85 + 0.15 * shade);
    } else {
        let shaped = (in.tex & (1u << 18u)) != 0u;
        let round_pos = portal_at(in, n);
        let shape_pos = (floor(in.uv * 32.0) + 0.5) / 32.0;
        var e = select(round_pos, shape_pos, shaped);
        let rr = length(select(round_pos, in.uv, shaped));
        // A drawn rim samples the traced silhouette's radius once per terrain
        // pixel. Keep that raster separate from the swirl coordinates.
        let rim_rr = select(rr, shade, shaped);
        // ripples where things went through: they bend what is seen
        // through it, and their crests catch the light
        let ptx = normalize(cross(vec3<f32>(0.0, 1.0, 0.0), n) + vec3<f32>(1e-5, 0.0, 0.0));
        let pmid = vec3<f32>(bitcast<f32>(in.light.y), bitcast<f32>(in.light.z), bitcast<f32>(in.light.w));
        let prad = max(vec2<f32>(f32((in.ao >> 8u) & 255u), f32((in.ao >> 16u) & 255u)) / 64.0, vec2<f32>(0.04));
        let rip = ripple_at(pmid, ptx, n, round_pos * prad);
        // (the push, as it lies on the screen)
        let rw = ptx * rip.x + vec3<f32>(0.0, rip.y, 0.0);
        let g11 = dot(wdx, wdx);
        let g12 = dot(wdx, wdy);
        let g22 = dot(wdy, wdy);
        let rb = vec2<f32>(dot(rw, wdx), dot(rw, wdy));
        var rpx = vec2<f32>(g22 * rb.x - g12 * rb.y, g11 * rb.y - g12 * rb.x) / max(g11 * g22 - g12 * g12, 1e-12) * RIPPLE_SHIFT;
        let rlen = length(rpx);
        rpx = rpx * min(1.0, g.sky.z * 0.06 / max(rlen, 1e-4));
        e = e + rip.xy / prad * 0.35;
        if (pictured) {
            // the far side, in big pixels, pulled round a little toward the rim
            let px = max(PORTAL_VIEW_PX, floor(g.sky.z / PORTAL_VIEW_ROWS));
            let wob = vec2<f32>(sin(t * 2.1 + in.wpos.y * 2.7), cos(t * 1.7 + (in.wpos.x + in.wpos.z) * 2.3)) * max(4.0, g.sky.z / 130.0) * (0.5 + 1.6 * rr * rr);
            let sp = (floor((in.clip.xy + wob + rpx) / px) + 0.5) * px;
            // A recall's still stays anchored to the aperture as the camera moves.
            let still_uv = vec2<f32>(0.5) + 0.41 * vec2<f32>(round_pos.x, -round_pos.y)
                + wob / g.sky.yz + rip.xy * 0.07;
            let uv = clamp(select(sp / g.sky.yz, still_uv, mode == 3u), vec2<f32>(0.001), vec2<f32>(0.999));
            let seen = textureSampleLevel(portal_view, samp, uv, 0.0).rgb;
            let lum = dot(seen, vec3<f32>(0.3, 0.55, 0.15));
            // (Dec 5: the far side clear, in its own colours; the portal's
            // tint only gathers toward the rim)
            let edge_k = smoothstep(0.62, 0.92, rim_rr);
            rgb = mix(seen, tint * (0.55 + 0.75 * lum), 0.02 + 0.45 * edge_k) + tint * (0.01 * fl);
            // its swirls turn over the view, faintly, and only near the rim
            rgb = rgb + max(vortex_k(tint, e, 0.0) - vec3<f32>(0.016, 0.010, 0.042) - tint * 0.028, vec3<f32>(0.0)) * PORTAL_VIEW_SWIRL * (0.25 + 0.75 * edge_k);
            // The first real view blends into the same swirl already on screen.
            rgb = mix(vortex(tint, e), rgb, seen_k);
        } else {
            rgb = vortex(tint, e);
        }
        rgb = rgb + mix(tint, vec3<f32>(1.0), 0.6) * rip.z * RIPPLE_GLINT;
        // rings of light run out from its middle to the rim, one after
        // another (not over a view: they washed it out)
        let ring = fract(t * 0.5);
        if (abs(rr - ring * 0.9) < 0.03 && rr < 0.84) {
            rgb = rgb + tint * 0.16 * (1.0 - ring) * (1.0 - seen_k);
        }
        // the rim: its colour gathering toward the edge in flat bands,
        // nearly white at the very edge, all of it breathing
        let rim_phase = select(atan2(e.y, e.x) * 2.0, 0.0, shaped);
        let breathe = 0.02 * sin(t * 2.6 + rim_phase);
        // (over a view the bands are thinner: a glowing rim, the view clear)
        let vb = seen_k;
        if (rim_rr > 0.74 + 0.12 * vb + breathe) {
            rgb = rgb + tint * 0.10;
        }
        if (rim_rr > 0.83 + 0.06 * vb + breathe) {
            rgb = mix(rgb, tint, 0.45);
        }
        if (rim_rr > 0.90 + 0.03 * vb + breathe) {
            rgb = mix(rgb, tint, 0.8);
        }
        let eb = (in.tex >> 3u) & 15u;
        let px2 = floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.999)) * 2.0);
        let edge = !shaped && (((eb & 1u) != 0u && px2.x < 0.5) || ((eb & 2u) != 0u && px2.x > 0.5) || ((eb & 4u) != 0u && px2.y < 0.5) || ((eb & 8u) != 0u && px2.y > 0.5));
        if (edge || rim_rr > 0.965) {
            rgb = mix(tint, vec3<f32>(1.0), 0.6 + 0.25 * fl);
        }
    }
    // just lit: it comes up white-hot and cools to its colour
    rgb = mix(rgb, vec3<f32>(1.0), 1.0 - lx.a);
    if (g.params.w > 0.5) {
        rgb = distance_fog(rgb, in.wpos);
    }
    return vec4<f32>(rgb, 1.0);
}

// ===========================================================================
// Water's finishing touches (appended to terrain.wgsl; src/waterfx.rs has
// the CPU side and keeps the surf's timing alike):
// - the crests of the waves catching the light, a texel line at a time;
// - the surf on the shore: a dithered line of foam rolling in, breaking on
//   the edge and running back (the mesher marks shore corners depth 0).
// ===========================================================================

// The surf: seconds a wave takes, which cycles reach the shore, where in
// its cycle a wave reaches it (waterfx.rs SURF_*).
const SURF_PERIOD: f32 = 7.5;
const SURF_BIG: f32 = 0.4;
const SURF_ARRIVE: f32 = 0.45;

// How calm the water of this face lies (0 waves .. 1 still): the mesher
// writes it below zero in the whole part of u (waterfx.rs calm_of). Set by
// fs_trans for lit's swell and water_fx.
var<private> wfx_still: f32 = 0.0;

fn still_of(u: f32) -> f32 {
    return clamp(-floor((u + 3.5) / 8.0), 0.0, 4.0) / 4.0;
}

fn wfx_bayer4(p: vec2<i32>) -> f32 {
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    return (m[(p.x & 3) + (p.y & 3) * 4] + 0.5) / 16.0;
}

// The water's depth at `t` across its face (half blocks). A corner on the
// shore (depth 0) takes the mean of the face's other corners.
fn water_depth(in: VOut, t: vec2<f32>) -> f32 {
    var c = vec4<f32>(deep_of(in.light.x), deep_of(in.light.y), deep_of(in.light.z), deep_of(in.light.w));
    let wet = select(vec4<f32>(0.0), vec4<f32>(1.0), c > vec4<f32>(0.5));
    let n = dot(wet, vec4<f32>(1.0));
    let mean = select(1.0, dot(c, vec4<f32>(1.0)) / max(n, 1.0), n > 0.5);
    c = select(vec4<f32>(mean), c, c > vec4<f32>(0.5));
    return mix(mix(c.x, c.y, t.x), mix(c.z, c.w, t.x), t.y);
}

// How much foam a texel of the surf has (0, or how solid it is): `p` its
// place, `shore` how near the shore (1 at the water's edge), `cell` its texel.
fn surf_foam(p: vec2<f32>, shore: f32, cell: vec2<i32>, t: f32) -> f32 {
    let off = 0.35 * sin(p.x * 0.19 + p.y * 0.06) + 0.3 * sin(p.y * 0.23 - p.x * 0.08);
    let c = t / SURF_PERIOD + off;
    let ph = fract(c);
    let big = texel_hash(vec2<i32>(i32(floor(c)), 77)) > SURF_BIG;
    let reach = select(0.75, 1.0, big);
    let d = wfx_bayer4(cell);
    // lapping at the very edge all the time
    var k = smoothstep(0.72, 1.0, shore) * (0.5 + 0.3 * sin(t * 1.7 + p.x * 1.3 + p.y * 0.9));
    if (ph < SURF_ARRIVE) {
        // the line rolling in, a trail of broken foam behind it
        let at = mix(0.05, reach, ph / SURF_ARRIVE);
        if (abs(shore - at) < 0.12) {
            k = max(k, 0.92);
        } else if (shore < at) {
            k = max(k, 0.55 * (1.0 - (at - shore) / 0.35));
        }
    } else {
        // broken on the edge, it fizzes away as it runs back
        let back = (ph - SURF_ARRIVE) / 0.3;
        if (back < 1.0) {
            let edge = reach - 0.35 * back;
            k = max(k, select(0.0, 0.85 * (1.0 - back), shore > edge && shore < reach + 0.02));
        }
    }
    return select(0.0, 1.0, d < k);
}

fn water_fx(in: VOut, n: vec3<f32>, tx: Texel, o: vec4<f32>) -> vec4<f32> {
    let t = g.cam_pos.w;
    // (where the mesh was built: in a looping world, less its shift, so the
    // waves, surf and glints don't jump as you cross the seam)
    let wm = tx.mid + g.cam_pos.xyz - g.shift.xyz;
    let cell = vec2<i32>(floor(wm.xz * 16.0));
    var rgb = o.rgb;
    var a = o.a;
    let lit_k = 1.0 - select(0.0, fog_amount(in.wpos), g.params.w > 0.5);

    // the crests catch the light: a line of lighter texels along each
    let h = wave_h(floor(wm.xz * 16.0) / 16.0, false);
    if (wfx_still < 0.5 && h > WAVE_A + WAVE_B - 0.005 && wfx_bayer4(cell + vec2<i32>(2, 1)) < 0.5) {
        rgb = rgb * (1.0 + 0.12 * lit_k);
    }

    // the surf, where the face touches the shore, out under the sky (none
    // on a cave's still pool)
    let s4 = select(vec4<f32>(0.0), vec4<f32>(1.0), vec4<f32>(deep_of(in.light.x), deep_of(in.light.y), deep_of(in.light.z), deep_of(in.light.w)) < vec4<f32>(0.5));
    if (any(s4 > vec4<f32>(0.5)) && levels(in.light.x).x > 9.0) {
        let u = (floor(clamp(in.uv, vec2<f32>(0.0), vec2<f32>(0.99999)) * 16.0) + 0.5) / 16.0;
        let shore = mix(mix(s4.x, s4.y, u.x), mix(s4.z, s4.w, u.x), u.y);
        // (none on a pond: fading in with the body's size)
        let f = surf_foam(wm.xz, shore, cell, t) * step(texel_hash(cell + vec2<i32>(31, 17)) * 0.999, 1.0 - wfx_still);
        if (f > 0.0) {
            let white = lit(in, vec4<f32>(0.9, 0.96, 1.0, 1.0), n, tx, false).rgb;
            rgb = white;
            a = max(a, 0.93);
        }
    }

    // (no glint of the sun or the moon on the water: the user, Dec 7,
    // "there shouldn't be sun/moon reflection in the water")
    return vec4<f32>(rgb, a);
}
