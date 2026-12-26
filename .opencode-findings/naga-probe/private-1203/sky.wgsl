// Pebble's sky: Beta's day cycle and horizon fog band, drawn as pixel art.
//
// Everything here is worked out once per "sky pixel", a few screen pixels
// wide, so the sky reads as a pixel painting behind the blocks: banded
// gradients with dithered band edges, a round sun inside stepped glow rings
// with sparks drifting off it, god rays at dawn and dusk, a cratered moon,
// twinkling stars that turn with the sky, and a far layer of clouds whose
// edges catch the light.
//
// The sky pixels belong to the sky, not to the screen: they sit on the six
// faces of a cube round the camera (see "the sky cube" below), and the screen
// just looks at them. Turning, bobbing or tilting the view moves them the way
// it moves a block's texture; none of them is worked out afresh, so nothing
// in the sky crawls or flickers as you move.
//
// What moves with the day (the sun with its glow, rays and sparks, the moon
// and its halo, the stars) is drawn straight onto the screen in fs_sky_up,
// each as one stiff picture laid from the whole screen pixel it is at this
// frame, in cells a sky pixel across. So it glides a screen pixel at a time
// however fast the day goes and never changes shape on the way: no ring,
// ray or edge of it hops a sky pixel on its own, and nothing of it is
// sampled through a turning grid (which made the discs wobble and shake).

struct Globals {
    view_proj: mat4x4<f32>,
    inv_view_proj: mat4x4<f32>, // the sky projection, with no camera translation
    cam_pos: vec4<f32>,    // xyz, w = seconds
    fog_color: vec4<f32>,
    sky_color: vec4<f32>,  // rgb = Beta's sky colour, w = star brightness (0..0.5)
    sunrise: vec4<f32>,    // Beta's dawn/dusk glow colour, a = how strong
    sun_dir: vec4<f32>,    // xyz towards the sun, w = celestial angle (0..1)
    fog: vec4<f32>,        // start, end, sky light taken away, light mode
    params: vec4<f32>,
    extra: vec4<f32>,      // x = night vision, y = sky mode
    sky: vec4<f32>,        // x = sky pixels along a cube face, yz = screen size, w = focal length (px)
    lights: array<vec4<f32>, 8>,
    light_cols: array<vec4<f32>, 8>,
    carried: vec4<f32>,
    water: vec4<f32>,      // x = how far the camera is under water 0..1, y = how overcast 0..1, z = how far round you have looked (void_screen)
    visual_sky: vec4<f32>,
    cloud_ink: vec4<f32>,
    void_ink: vec4<f32>,
};

@group(0) @binding(0) var<uniform> g: Globals;
// the finished sky cube, one texel per sky pixel (for fs_sky_up)
@group(1) @binding(0) var sky_tex: texture_2d<f32>;

// The far-off birds: how many flocks there are, how fast they cross the sky
// (radians a second), how high they fly (radians up from the horizon), their
// wing beats a second (four to a flap), and how dark they are.
const BIRD_FLOCKS: i32 = 2;
const BIRD_SPEED: f32 = 0.012;
const BIRD_LOW: f32 = 0.08;
const BIRD_HIGH: f32 = 0.34;
const BIRD_FLAP: f32 = 5.0;
// A flock shows for BIRD_STAY seconds out of every BIRD_EVERY or so.
const BIRD_STAY: f32 = 9.0;
const BIRD_EVERY: f32 = 67.0;
const BIRD_INK: vec3<f32> = vec3<f32>(0.11, 0.13, 0.2);
const BIRD_DARK: f32 = 0.62;
const TAU: f32 = 6.2831853;
const PI: f32 = 3.14159265;
/// Angular radii of the sun and moon (radians).
const SUN_R: f32 = 0.072;
const MOON_R: f32 = 0.05;
/// Star grid cells along each edge of a cube face.
const STAR_G: f32 = 40.0;

struct FOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) ndc: vec2<f32>,
};

@vertex
fn vs_full(@builtin(vertex_index) i: u32) -> FOut {
    let p = vec2<f32>(f32((i << 1u) & 2u), f32(i & 2u)) * 2.0 - 1.0;
    var o: FOut;
    o.clip = vec4<f32>(p, 0.0, 1.0);
    o.ndc = p;
    return o;
}

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------

fn hash12(p: vec2<f32>) -> f32 {
    var p3 = fract(vec3<f32>(p.x, p.y, p.x) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

fn hash13(p: vec3<f32>) -> f32 {
    var p3 = fract(p * 0.1031);
    p3 += dot(p3, p3.zyx + 31.32);
    return fract((p3.x + p3.y) * p3.z);
}

fn hash41(p: f32) -> vec4<f32> {
    var p4 = fract(vec4<f32>(p) * vec4<f32>(0.1031, 0.1030, 0.0973, 0.1099));
    p4 += dot(p4, p4.wzxy + 33.33);
    return fract((p4.xxyz + p4.yzzw) * p4.zywx);
}

fn hash43(p: vec3<f32>) -> vec4<f32> {
    var p4 = fract(vec4<f32>(p.x, p.y, p.z, p.x) * vec4<f32>(0.1031, 0.1030, 0.0973, 0.1099));
    p4 += dot(p4, p4.wzxy + 33.33);
    return fract((p4.xxyz + p4.yzzw) * p4.zywx);
}

// ordered dithering threshold for a sky pixel, 0..1
fn bayer(c: vec2<f32>) -> f32 {
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    let x = u32(c.x) & 3u;
    let y = u32(c.y) & 3u;
    return (m[y * 4u + x] + 0.5) / 16.0;
}

// x (0..1) as one of n+1 flat steps. The last stretch of each step is
// dithered into the next one, the way pixel artists soften a band edge.
fn band(x: f32, n: f32, dith: f32) -> f32 {
    let s = clamp(x, 0.0, 1.0) * n;
    let b = floor(s);
    let up = select(0.0, 1.0, dith < (s - b - 0.6) / 0.4 * 0.5);
    return min((b + up) / n, 1.0);
}

fn vnoise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    let a = hash12(i);
    let b = hash12(i + vec2<f32>(1.0, 0.0));
    let c = hash12(i + vec2<f32>(0.0, 1.0));
    let d = hash12(i + vec2<f32>(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

fn fbm(p: vec2<f32>) -> f32 {
    var s = 0.0;
    var amp = 0.5;
    var q = p;
    for (var i = 0; i < 4; i++) {
        s += amp * vnoise(q);
        q = q * 2.03 + vec2<f32>(11.3, 7.7);
        amp *= 0.5;
    }
    return s / 0.9375;
}

// the view ray through a framebuffer pixel
fn ray_dir(px: vec2<f32>) -> vec3<f32> {
    let scr = g.sky.yz;
    let ndc = vec2<f32>(px.x / scr.x * 2.0 - 1.0, 1.0 - px.y / scr.y * 2.0);
    // (depth is reversed: 0 is the far plane, 1 the near: camera.rs)
    let a = g.inv_view_proj * vec4<f32>(ndc, 0.0, 1.0);
    let b = g.inv_view_proj * vec4<f32>(ndc, 1.0, 1.0);
    return normalize(a.xyz * b.w - b.xyz * a.w);
}

// ---------------------------------------------------------------------------
// the sky cube
// ---------------------------------------------------------------------------
//
// Six faces of N x N sky pixels (N = g.sky.x), laid three across and two
// down in one texture. The faces are "equi-angular": a sky pixel covers the
// same angle wherever it is on its face, so sky pixels are one size all over
// the sky.

// towards face f, then its right and its down, as seen from inside the cube
// by someone standing up and facing north (sideways faces), or facing north
// and tipping their head back or forward (the top and bottom)
fn face_basis(f: u32) -> mat3x3<f32> {
    switch f {
        case 0u: {
            return mat3x3<f32>(vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, 0.0, 1.0), vec3<f32>(0.0, -1.0, 0.0));
        }
        case 1u: {
            return mat3x3<f32>(vec3<f32>(-1.0, 0.0, 0.0), vec3<f32>(0.0, 0.0, -1.0), vec3<f32>(0.0, -1.0, 0.0));
        }
        case 2u: {
            return mat3x3<f32>(vec3<f32>(0.0, 1.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, 0.0, -1.0));
        }
        case 3u: {
            return mat3x3<f32>(vec3<f32>(0.0, -1.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, 0.0, 1.0));
        }
        case 4u: {
            return mat3x3<f32>(vec3<f32>(0.0, 0.0, 1.0), vec3<f32>(-1.0, 0.0, 0.0), vec3<f32>(0.0, -1.0, 0.0));
        }
        default: {
            return mat3x3<f32>(vec3<f32>(0.0, 0.0, -1.0), vec3<f32>(1.0, 0.0, 0.0), vec3<f32>(0.0, -1.0, 0.0));
        }
    }
}

// the face a direction falls on
fn dir_face(d: vec3<f32>) -> u32 {
    let a = abs(d);
    if (a.x >= a.y && a.x >= a.z) {
        return select(1u, 0u, d.x > 0.0);
    }
    if (a.y >= a.z) {
        return select(3u, 2u, d.y > 0.0);
    }
    return select(5u, 4u, d.z > 0.0);
}

// Where direction d lands on face f, in sky pixels with their centres on
// whole numbers. It runs on past the face's edge for a direction on a
// neighbouring face; z = 0 when d is behind the face's plane.
fn face_pos(f: u32, d: vec3<f32>) -> vec3<f32> {
    let b = face_basis(f);
    let z = dot(d, b[0]);
    if (z <= 0.02) {
        return vec3<f32>(-1.0e4, -1.0e4, 0.0);
    }
    let e = atan(vec2<f32>(dot(d, b[1]), dot(d, b[2])) / z) * (4.0 / PI);
    return vec3<f32>((e * 0.5 + 0.5) * g.sky.x - 0.5, 1.0);
}

// the direction through the middle of sky pixel p of face f
fn face_dir(f: u32, p: vec2<f32>) -> vec3<f32> {
    let b = face_basis(f);
    let uv = tan(((p + 0.5) / g.sky.x * 2.0 - 1.0) * (PI / 4.0));
    return normalize(b[0] + b[1] * uv.x + b[2] * uv.y);
}

// the sky turns about the X axis with the celestial angle (Beta's renderSky:
// yaw -90 degrees, then pitch by the angle); these go to and from its frame
fn to_cel(w: vec3<f32>, a: f32) -> vec3<f32> {
    let s = sin(a);
    let c = cos(a);
    return vec3<f32>(w.z, w.y * c - w.x * s, -w.y * s - w.x * c);
}

fn from_cel(v: vec3<f32>, a: f32) -> vec3<f32> {
    let s = sin(a);
    let c = cos(a);
    return vec3<f32>(-(v.y * s + v.z * c), v.y * c - v.z * s, v.x);
}

// cube face (0..5) and the position on it (-1..1) of a direction
fn cube_face(c: vec3<f32>) -> vec3<f32> {
    let a = abs(c);
    if (a.x >= a.y && a.x >= a.z) {
        return vec3<f32>(select(1.0, 0.0, c.x > 0.0), c.y / a.x, c.z / a.x);
    }
    if (a.y >= a.z) {
        return vec3<f32>(select(3.0, 2.0, c.y > 0.0), c.x / a.y, c.z / a.y);
    }
    return vec3<f32>(select(5.0, 4.0, c.z > 0.0), c.x / a.z, c.y / a.z);
}

fn cube_dir(face: f32, uv: vec2<f32>) -> vec3<f32> {
    let f = i32(face + 0.5);
    if (f == 0) {
        return vec3<f32>(1.0, uv.x, uv.y);
    }
    if (f == 1) {
        return vec3<f32>(-1.0, uv.x, uv.y);
    }
    if (f == 2) {
        return vec3<f32>(uv.x, 1.0, uv.y);
    }
    if (f == 3) {
        return vec3<f32>(uv.x, -1.0, uv.y);
    }
    if (f == 4) {
        return vec3<f32>(uv.x, uv.y, 1.0);
    }
    return vec3<f32>(uv.x, uv.y, -1.0);
}

// Match the terrain's distance fog to the sky horizon. Keep in sync with terrain.wgsl.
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

// glow ring colours from the outside (0) in (1)
fn dusk_ring(x: f32) -> vec3<f32> {
    let c0 = vec3<f32>(0.52, 0.30, 0.52);
    let c1 = vec3<f32>(0.85, 0.38, 0.44);
    let c2 = mix(vec3<f32>(0.98, 0.55, 0.32), g.sunrise.rgb, 0.25);
    let c3 = vec3<f32>(1.00, 0.75, 0.40);
    let c4 = vec3<f32>(1.00, 0.92, 0.64);
    if (x < 0.25) {
        return mix(c0, c1, x / 0.25);
    }
    if (x < 0.5) {
        return mix(c1, c2, (x - 0.25) / 0.25);
    }
    if (x < 0.75) {
        return mix(c2, c3, (x - 0.5) / 0.25);
    }
    return mix(c3, c4, (x - 0.75) / 0.25);
}

fn day_ring(x: f32) -> vec3<f32> {
    return mix(vec3<f32>(0.78, 0.87, 1.0), vec3<f32>(1.0, 0.98, 0.88), x);
}

// ---------------------------------------------------------------------------
// the pieces
// ---------------------------------------------------------------------------

// A round pixel disc `r` sky pixels across the middle, at offset `o` (in sky
// pixels) from its centre: 0 outside, 1 rim, 2 body, 3 core.
fn disc(o: vec2<f32>, r: f32) -> f32 {
    let dist = length(o);
    if (dist > r + 0.35) {
        return 0.0;
    }
    if (dist > r - 1.2) {
        return 1.0;
    }
    if (dist > r * 0.55) {
        return 2.0;
    }
    return 3.0;
}

// Paint the sky behind the world: each screen pixel shows the sky pixel its
// view ray falls in.
// The void's sky, painted straight onto the screen: six sheets of specks,
// one behind another. Each slides across the screen as you turn your head,
// the near sheets nearly as fast as the world does and the far ones far
// slower, so they part and cross; each also drifts by itself all the
// while, and shifts a little as you walk. Square pixels, a few screen
// pixels across, moving a screen pixel at a time.
// How far the nearest sheet slides when you turn your head: 1.0 is as far
// as a real far-off sky would (a turn of so many radians moves it that many
// times the view's focal length in pixels, at the middle of the screen, on
// any size of window); less is heavier and farther. The sheets behind it
// slide less, as before. Then: how far a step you walk slides it, and how
// many cells a second the blue ones run.
const VOID_TURN: f32 = 1.0;
const VOID_WALK: f32 = 0.7;
const VOID_WHIZ: f32 = 5.0;

fn color_void(rgb: vec3<f32>) -> vec3<f32> {
    if (g.void_ink.w < 0.5) {
        return rgb;
    }
    let brightness = max(rgb.r, max(rgb.g, rgb.b));
    let shadow = min(rgb.r, min(rgb.g, rgb.b)) * 0.5;
    let tint = vec3<f32>(shadow) + g.void_ink.rgb * brightness * 0.9;
    return mix(tint, vec3<f32>(brightness), smoothstep(0.38, 0.9, brightness) * 0.28);
}

fn void_screen(px: vec2<f32>) -> vec3<f32> {
    let t = g.cam_pos.w;
    let fwd = ray_dir(g.sky.yz * 0.5);
    // (how far round you have looked, as the game counts it: g.water.z)
    let yaw = g.water.z;
    let pitch = asin(clamp(fwd.y, -1.0, 1.0));
    // the focal length of the usual 70 degree view on this window, in
    // pixels (not the view's own just now, or the specks would swim
    // whenever the view widens)
    let focal = g.sky.z * 0.5 / 0.70021;
    let unit = max(2.0, floor(g.sky.z / 270.0));
    let grain = hash12(floor(px / unit) + vec2<f32>(3.0, 7.0));
    var rgb = vec3<f32>(0.008, 0.020, 0.034) * (0.7 + 0.6 * grain);
    let walk = vec2<f32>(g.cam_pos.x + g.cam_pos.z, g.cam_pos.y);
    for (var k = 5; k >= 0; k = k - 1) {
        let kf = f32(k);
        // (the near sheets' specks are bigger)
        let size = unit + max(0.0, 2.0 - kf);
        // how many of its cells go by in a full turn: fewer, the farther
        let round_k = max(floor(TAU * focal * VOID_TURN * pow(0.72, kf) / size), 16.0);
        let drift = vec2<f32>(cos(0.5 + kf * 0.35), sin(0.5 + kf * 0.35)) * (7.0 - kf) * 0.55 * t;
        // (it goes the way the world goes as you turn)
        let off = vec2<f32>(-yaw / TAU, -pitch / TAU) * round_k + drift + walk * (VOID_WALK / (1.0 + kf));
        let q = px + floor(off * size);
        var cell = floor(q / size);
        cell.x = cell.x - round_k * floor(cell.x / round_k);
        let near = 1.0 - kf * 0.13;
        let h = void_speck(cell, kf);
        let hh = fract(h * 517.3);
        // the dust: dim teal and green, a rare dull rose
        if (h > 0.972) {
            var dc = vec3<f32>(0.04, 0.15, 0.16);
            if (hh > 0.55) { dc = vec3<f32>(0.05, 0.16, 0.10); }
            if (hh > 0.94) { dc = vec3<f32>(0.14, 0.06, 0.10); }
            rgb = max(rgb, dc * near * (0.3 + 0.7 * fract(hh * 7.0)));
        }
        // bright pale-teal pixels with a faint tail hanging under them
        if (h > 0.9989) {
            rgb = max(rgb, vec3<f32>(0.34, 0.74, 0.76) * near * (0.55 + 0.45 * fract(hh * 9.0)));
        } else if (void_speck(cell + vec2<f32>(0.0, -1.0), kf) > 0.9989) {
            rgb = max(rgb, vec3<f32>(0.09, 0.27, 0.28) * near);
        }
        // blue ones, whizzing along their rows: each row its own way and
        // pace, with a short tail streaming behind
        let rs = hash12(vec2<f32>(cell.y, kf * 13.7 + 5.0));
        let way = select(-1.0, 1.0, rs > 0.5);
        // (a little surge and lull, so they dart rather than slide)
        let pace = VOID_WHIZ * (0.35 + fract(rs * 37.0)) * (1.0 - kf * 0.1);
        let run = t * pace + sin(t * (0.6 + fract(rs * 91.0)) + rs * 40.0) * 1.5;
        let bx = cell.x + way * floor(run);
        let b0 = vec2<f32>(bx - round_k * floor(bx / round_k), cell.y);
        let b1 = vec2<f32>(bx - way - round_k * floor((bx - way) / round_k), cell.y);
        let b2 = vec2<f32>(bx - way * 2.0 - round_k * floor((bx - way * 2.0) / round_k), cell.y);
        if (void_speck(b0, kf) < 0.0008) {
            rgb = max(rgb, vec3<f32>(0.10, 0.36, 0.95) * near);
        } else if (void_speck(b1, kf) < 0.0008) {
            rgb = max(rgb, vec3<f32>(0.07, 0.24, 0.62) * near);
        } else if (void_speck(b2, kf) < 0.0008) {
            rgb = max(rgb, vec3<f32>(0.03, 0.10, 0.26) * near);
        }
    }
    return mix(color_void(rgb), g.fog_color.rgb, g.water.x);
}

// Where direction w lands on the screen, in pixels (z = 1), or z = 0 when it
// is too far round to the side or behind to be worth drawing round.
fn screen_of(w: vec3<f32>) -> vec3<f32> {
    let c = g.view_proj * vec4<f32>(w, 0.0);
    if (c.w <= 0.17) {
        return vec3<f32>(0.0);
    }
    let n = c.xy / c.w;
    return vec3<f32>((n.x * 0.5 + 0.5) * g.sky.y, (0.5 - n.y * 0.5) * g.sky.z, 1.0);
}

// The sun and the moon are each drawn as one stiff picture, in cells of
// `cp` screen pixels laid from the whole screen pixel the body is at. As it
// moves the whole picture moves with it, a screen pixel at a time, and
// never changes shape on the way.
struct Pin {
    cell: vec2<f32>,  // the cell the screen pixel is in, (0, 0) the body's own
    dir: vec3<f32>,   // the view ray through that cell's middle
    ok: bool,         // false: the body is off to the side (see screen_of)
};

fn pin(px: vec2<f32>, w: vec3<f32>, cp: f32) -> Pin {
    var o: Pin;
    let s = screen_of(w);
    o.ok = s.z > 0.5;
    if (!o.ok) {
        return o;
    }
    o.cell = floor((px - floor(s.xy) + floor(cp * 0.5)) / cp);
    o.dir = ray_dir(s.xy + o.cell * cp);
    return o;
}

// The stars, each a square of `cp` screen pixels at the whole screen pixel
// it is at, turning with the sky (their places are fixed on a grid over a
// cube in the turning sky's own frame); the brightest get a little cross.
fn stars(px: vec2<f32>, d: vec3<f32>, cp: f32, t: f32) -> vec3<f32> {
    let turn = g.sun_dir.w * TAU;
    let c = cube_face(to_cel(d, turn));
    let gc = floor((c.yz * 0.5 + 0.5) * STAR_G);
    var out = vec3<f32>(0.0);
    for (var j = -1; j <= 1; j++) {
        for (var i = -1; i <= 1; i++) {
            let k = gc + vec2<f32>(f32(i), f32(j));
            if (k.x < 0.0 || k.y < 0.0 || k.x >= STAR_G || k.y >= STAR_G) {
                continue;
            }
            let h = hash43(vec3<f32>(k, c.x * 7.0 + 3.0));
            if (h.x > 0.085) {
                continue;
            }
            let uv = (k + 0.15 + 0.7 * h.yz) / STAR_G * 2.0 - 1.0;
            let s = screen_of(from_cel(normalize(cube_dir(c.x, uv)), turn));
            if (s.z < 0.5) {
                continue;
            }
            let o = abs(floor((px - floor(s.xy)) / cp));
            let hb = hash13(vec3<f32>(k, c.x + 17.0));
            let tw = 0.7 + 0.3 * sin(t * (1.1 + 2.2 * hb) + h.w * TAU);
            var v = 0.0;
            if (o.x + o.y < 0.5) {
                v = (0.35 + 0.65 * hb) * tw;
            } else if (hb > 0.88 && o.x + o.y < 1.5) {
                v = 0.4 * tw;
            }
            if (v > 0.0) {
                let tint = select(vec3<f32>(0.82, 0.88, 1.0), vec3<f32>(1.0, 0.90, 0.74), h.w > 0.8);
                out = max(out, tint * v);
            }
        }
    }
    return out;
}

@fragment
fn fs_sky_up(in: FOut) -> @location(0) vec4<f32> {
    if (g.extra.y < -0.5) {
        return vec4<f32>(void_screen(floor(in.clip.xy)), 1.0);
    }
    let d = ray_dir(in.clip.xy);
    let f = dir_face(d);
    let n = i32(g.sky.x);
    let p = clamp(vec2<i32>(round(face_pos(f, d).xy)), vec2<i32>(0), vec2<i32>(n - 1));
    let fi = i32(f);
    let world = textureLoad(sky_tex, p + vec2<i32>(fi % 3, fi / 3) * n, 0);
    var col = world.rgb;
    // (world.a: how much of the sky shows past the clouds, birds and haze)
    let open = world.a;
    // the stars and the bodies show above the horizon, taken at the sky
    // pixel's middle so that edge sits on the sky's grid
    let seen = smoothstep(-0.02, 0.03, face_dir(f, vec2<f32>(p)).y) * open;
    let px = floor(in.clip.xy);
    // the angle one sky pixel covers, and as many whole screen pixels
    let alpha = (PI * 0.5) / g.sky.x;
    let cp = max(1.0, round(alpha * g.sky.w));
    let t = g.cam_pos.w;
    let tw = g.sunrise.a;
    let sun = g.sun_dir.xyz;
    let moon = -sun;
    let sun_up = smoothstep(-0.32, -0.02, sun.y);
    let moon_up = smoothstep(-0.12, 0.05, moon.y);
    let sp = pin(px, sun, cp);
    let mp = pin(px, moon, cp);
    // (off to the side, the glows fall back on the sky's own grid)
    let wd = face_dir(f, vec2<f32>(p));
    let wdith = bayer(vec2<f32>(p));

    // --- the moon's faint cold halo
    if (moon_up > 0.0) {
        let md = select(wd, mp.dir, mp.ok);
        let dith = select(wdith, bayer(mp.cell + 1024.0), mp.ok);
        let am = acos(clamp(dot(md, moon), -1.0, 1.0));
        let halo = band(exp(-am / 0.11), 3.0, dith);
        col = mix(col, vec3<f32>(0.56, 0.62, 0.92), halo * 0.22 * moon_up * smoothstep(-0.02, 0.03, md.y) * open);
    }

    // --- the sun's glow: stepped rings, wide and warm at dawn and dusk,
    // small and pale at midday, gone once the sun is well down
    let sd = select(wd, sp.dir, sp.ok);
    let sdith = select(wdith, bayer(sp.cell + 1024.0), sp.ok);
    let ang = acos(clamp(dot(sd, sun), -1.0, 1.0));
    if (sun_up > 0.0) {
        let width = mix(0.075, 0.24, tw);
        let gl = band(exp(-ang / width), 7.0, sdith);
        let ring = mix(day_ring(gl), dusk_ring(gl), tw);
        col = mix(col, ring, gl * mix(0.40, 0.88, tw) * sun_up * smoothstep(-0.25, 0.02, sd.y) * open);
    }

    // --- god rays at dawn and dusk: still spokes from the sun, a few wide
    // and soft, some thin, each breathing slowly. They are measured round the
    // sun on the sky itself, so they hold still as the view turns.
    if (tw > 0.01 && sd.y > 0.0 && sun_up > 0.0 && dot(sd, sun) > 0.0) {
        var e1 = cross(sun, vec3<f32>(0.0, 1.0, 0.0));
        e1 = select(vec3<f32>(1.0, 0.0, 0.0), normalize(e1), dot(e1, e1) > 1.0e-6);
        let e2 = cross(e1, sun);
        let s = (atan2(dot(sd, e2), dot(sd, e1)) / TAU + 0.5) * 44.0;
        let sec = floor(s);
        let h = hash12(vec2<f32>(sec, 5.0));
        let w = 0.15 + 0.55 * hash12(vec2<f32>(sec, 9.0));
        let on = select(0.0, 1.0, h > 0.6 && abs(fract(s) - 0.5) < w * 0.5);
        // they reach across most of the screen's height
        let reach = 0.9 * g.sky.z / g.sky.w;
        let fall = clamp(1.0 - ang / reach, 0.0, 1.0) * smoothstep(SUN_R * 1.4, SUN_R * 3.0, ang);
        let breathe = 0.7 + 0.3 * sin(t * 0.35 + sec * 1.9);
        let ra = on * fall * breathe * tw * 0.24 * sun_up * smoothstep(0.0, 0.1, sd.y);
        let q = floor(ra * 14.0 + sdith) / 14.0;
        col = mix(col, vec3<f32>(1.0, 0.88, 0.62), q);
    }

    // --- stars
    let star_a = g.sky_color.w * 2.0;
    if (star_a > 0.002 && seen > 0.0) {
        col += stars(px, d, cp, t) * star_a * seen;
    }

    // --- the moon, opposite the sun
    if (moon_up > 0.0 && mp.ok) {
        let r = MOON_R / alpha;
        let o = mp.cell;
        let k = disc(o, r);
        if (k > 0.0) {
            var mcol = vec3<f32>(0.88, 0.90, 0.99);
            if (k < 1.5 || (o.x + o.y > r * 0.55 && k < 2.5)) {
                // the lower right edge in shade
                mcol = vec3<f32>(0.70, 0.74, 0.90);
            }
            if (o.x + o.y < -r * 0.6 && k > 1.5) {
                mcol = vec3<f32>(0.97, 0.98, 1.0);
            }
            if (hash12(o + 31.0) > 0.86 && k > 1.5) {
                mcol = vec3<f32>(0.66, 0.70, 0.86);
            }
            col = mix(col, mcol, moon_up * seen);
        }
    }

    // --- the sun: a round pixel disc, sparks drifting off it
    if (sun_up > 0.0 && sp.ok) {
        let rs = SUN_R / alpha;
        let o = sp.cell;
        let k = disc(o, rs);
        if (k > 0.0) {
            let rim = mix(vec3<f32>(1.0, 0.90, 0.60), vec3<f32>(1.0, 0.64, 0.32), tw);
            let body = mix(vec3<f32>(1.0, 0.97, 0.80), vec3<f32>(1.0, 0.82, 0.48), tw);
            let core = mix(vec3<f32>(1.0, 1.0, 0.94), vec3<f32>(1.0, 0.93, 0.68), tw);
            let c = select(select(rim, body, k > 1.5), core, k > 2.5);
            col = mix(col, c, sun_up * seen);
        }
        let dist = length(o);
        if (dist < rs * 3.8 + 2.0 && dist > rs - 1.0) {
            var spark = 0.0;
            for (var i = 0; i < 28; i++) {
                let h = hash41(f32(i) * 1.37 + 1.0);
                let life = fract(t * (0.03 + 0.05 * h.y) + h.z);
                let rad = rs * (1.05 + 2.6 * life) + 1.0;
                let a = h.x * TAU + t * 0.05 * (h.w - 0.5);
                let pc = round(vec2<f32>(cos(a), sin(a)) * rad);
                let e = abs(o - pc);
                let fade = (1.0 - life) * (1.0 - life);
                if (e.x + e.y < 0.5) {
                    spark += fade;
                } else if (h.w > 0.72 && e.x + e.y < 1.5) {
                    spark += fade * 0.45;
                }
            }
            let sc_col = mix(vec3<f32>(1.0, 0.98, 0.86), vec3<f32>(1.0, 0.86, 0.55), tw);
            col = mix(col, sc_col, clamp(spark, 0.0, 1.0) * mix(0.5, 0.9, tw) * sun_up * seen);
        }
    }
    return vec4<f32>(col, 1.0);
}

// The void's sky (g.extra.y < 0): the deep a portal shows, all round you.
// Sheets of dust in flat steps and stars a pixel or two across, each sheet
// drifting its own slow way; all on the sky's own pixels.
fn vs_noise3(p: vec3<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    let a = mix(mix(hash13(i), hash13(i + vec3<f32>(1.0, 0.0, 0.0)), u.x), mix(hash13(i + vec3<f32>(0.0, 1.0, 0.0)), hash13(i + vec3<f32>(1.0, 1.0, 0.0)), u.x), u.y);
    let b = mix(mix(hash13(i + vec3<f32>(0.0, 0.0, 1.0)), hash13(i + vec3<f32>(1.0, 0.0, 1.0)), u.x), mix(hash13(i + vec3<f32>(0.0, 1.0, 1.0)), hash13(i + vec3<f32>(1.0, 1.0, 1.0)), u.x), u.y);
    return mix(a, b, u.z);
}

fn void_speck(cell: vec2<f32>, kf: f32) -> f32 {
    return hash12(cell + vec2<f32>(kf * 191.0, kf * 73.0));
}

// The void's sky is laid out on the sky's own pixel grid, so every speck is
// a clean square: f is the cube face, px the sky pixel on it.
fn void_sky(f: u32, px: vec2<f32>, t: f32) -> vec3<f32> {
    let b = face_basis(f);
    let cam = vec2<f32>(dot(g.cam_pos.xyz, b[1]), dot(g.cam_pos.xyz, b[2]));
    let ff = f32(f) * 37.0;
    // deep navy, mottled a little so it is never flat
    let grain = hash12(px + vec2<f32>(ff, 3.0));
    let blot = hash12(floor(px / 12.0) + vec2<f32>(ff, 9.0));
    var rgb = vec3<f32>(0.008, 0.022, 0.034) * (0.6 + 0.5 * grain + 0.3 * blot);
    // sheets of specks one behind another: the near ones slide past as you
    // move, the far ones hardly stir, and each sheet drifts its own way
    for (var k = 5; k >= 0; k = k - 1) {
        let kf = f32(k);
        let far = 1.0 + kf * 0.9;
        let slide = vec2<f32>(cos(kf * 2.4), 0.3 * sin(kf * 1.3)) * t * 0.12;
        let size = select(1.0, 2.0, k == 0);
        let cell = floor((px + (cam * 0.16 + slide) / far) / size) + vec2<f32>(ff, 0.0);
        let near = 1.0 - kf * 0.12;
        let h = void_speck(cell, kf);
        let hh = fract(h * 517.3);
        // the dust: dim teal and green, a rare dull rose
        if (h > 0.955) {
            var dc = vec3<f32>(0.04, 0.15, 0.16);
            if (hh > 0.55) { dc = vec3<f32>(0.05, 0.16, 0.10); }
            if (hh > 0.94) { dc = vec3<f32>(0.14, 0.06, 0.10); }
            rgb = max(rgb, dc * near * (0.3 + 0.7 * fract(hh * 7.0)));
        }
        // bright pale-teal pixels with a faint tail hanging under them
        if (h > 0.9982) {
            rgb = max(rgb, vec3<f32>(0.34, 0.74, 0.76) * near * (0.55 + 0.45 * fract(hh * 9.0)));
        } else if (void_speck(cell + vec2<f32>(0.0, -1.0), kf) > 0.9982) {
            rgb = max(rgb, vec3<f32>(0.09, 0.27, 0.28) * near);
        }
        // blue ones, smeared sideways into short dashes
        if (h < 0.0016) {
            rgb = max(rgb, vec3<f32>(0.10, 0.36, 0.95) * near);
        } else if (void_speck(cell + vec2<f32>(1.0, 0.0), kf) < 0.0016) {
            rgb = max(rgb, vec3<f32>(0.07, 0.24, 0.62) * near);
        } else if (void_speck(cell + vec2<f32>(2.0, 0.0), kf) < 0.0016) {
            rgb = max(rgb, vec3<f32>(0.03, 0.10, 0.26) * near);
        }
    }
    return color_void(rgb);
}

// Drawn into the sky cube's texture: each fragment is one sky pixel.
@fragment
fn fs_sky(in: FOut) -> @location(0) vec4<f32> {
    let n = g.sky.x;
    let px = floor(in.clip.xy);
    let fc = floor(px / n);
    let cell = px - fc * n;
    let f = u32(fc.x + fc.y * 3.0);
    let d = face_dir(f, cell);
    // only what is on screen (and a rim round it) is worth working out
    let cp = g.view_proj * vec4<f32>(d, 0.0);
    if (cp.w <= 0.0 || abs(cp.x) > cp.w * 1.12 || abs(cp.y) > cp.w * 1.12) {
        return vec4<f32>(g.fog_color.rgb, 1.0);
    }
    // the angle one sky pixel covers
    let alpha = (PI * 0.5) / n;
    let t = g.cam_pos.w;
    if (g.extra.y < -0.5) {
        return vec4<f32>(void_sky(f, cell, t), 1.0);
    }
    let sun = g.sun_dir.xyz;
    let day = clamp(g.sky_color.b, 0.0, 1.0);
    let tw = g.sunrise.a;
    let dith = bayer(cell);
    let sky_end = max(g.fog.y, 32.0);
    let horizon = horizon_tint(d, g.fog_color.rgb);

    // --- the gradient: Beta's sky colour high up, its fog band at the
    // horizon, in flat bands. Bands are spread by elevation, not by fog
    // distance, so the upper sky gets its share of them.
    let fz = min(16.0 / sky_end, 0.999);
    var col: vec3<f32>;
    var haze: f32;
    {
        // (under the horizon the same sky, mirrored: no dark band of void
        // lying under the land's edge, and open sky below floating islands)
        let sky_rgb = select(g.sky_color.rgb, g.visual_sky.rgb, g.visual_sky.w > 0.5);
        var zen = sky_rgb * vec3<f32>(0.88, 0.93, 1.0);
        zen = mix(zen, vec3<f32>(0.25, 0.21, 0.47) * (0.4 + 0.6 * day), tw * 0.75);
        zen = max(zen, vec3<f32>(0.016, 0.02, 0.065));
        haze = clamp((16.0 / max(abs(d.y), 0.0005)) / sky_end, 0.0, 1.0);
        let q = band(sqrt((haze - fz) / (1.0 - fz)), 9.0, dith);
        col = mix(zen, horizon, fz + (1.0 - fz) * q * q);
    }
    let above = smoothstep(-0.02, 0.03, d.y);

    // (the sun and the moon, their glow and rays, and the stars are laid
    // over this in fs_sky_up.) How much of them shows through here:
    var open = 1.0;
    let sun_up = smoothstep(-0.32, -0.02, sun.y);
    let ang = acos(clamp(dot(d, sun), -1.0, 1.0));

    // --- far clouds: a layer of noise seen across a high plane, in three
    // flat tones, thinner overhead so the clouds bank up toward the horizon.
    // Edges turned to the light catch it (the sun's side at dawn and dusk,
    // the top side at midday); thick middles stay in shade.
    if (g.extra.y > 0.5 && d.y > 0.012) {
        let flat = d.xz / (d.y + 0.18);
        let p = flat * 3.0 + vec2<f32>(t * 0.012, t * 0.005);
        let cov = mix(0.60, 0.55, tw) + 0.10 * smoothstep(0.35, 0.9, d.y);
        let n0 = fbm(p);
        if (n0 > cov) {
            let lh = length(sun.xz);
            let up_dir = -flat / max(length(flat), 0.0001);
            let sun_dir2 = select(up_dir, sun.xz / max(lh, 0.0001), lh > 0.0001);
            let ldir = normalize(mix(up_dir, sun_dir2, smoothstep(0.1, 0.6, lh)) + vec2<f32>(0.00001, 0.0));
            let n1 = fbm(p + ldir * 0.09);
            let deep = n0 - cov + (dith - 0.5) * 0.02;
            let lit = (n0 - n1) * 16.0;
            var tone = 0.5;
            if (deep > 0.085) {
                tone = 0.0;
            }
            if (lit > 0.3 && deep < 0.055) {
                tone = 1.0;
            }
            // day, night and dusk palettes: shade, body, lit edge
            let near_sun = exp(-ang / 0.3) * sun_up;
            let lo = mix(mix(vec3<f32>(0.055, 0.065, 0.12), vec3<f32>(0.72, 0.79, 0.93), day), vec3<f32>(0.40, 0.28, 0.47), tw);
            let mid = mix(mix(vec3<f32>(0.10, 0.11, 0.19), vec3<f32>(0.90, 0.93, 0.99), day), vec3<f32>(0.74, 0.45, 0.53), tw);
            var hi = mix(mix(vec3<f32>(0.22, 0.25, 0.40), vec3<f32>(1.0, 1.0, 1.0), day), mix(vec3<f32>(1.0, 0.78, 0.50), g.sunrise.rgb, 0.2), tw);
            hi = mix(hi, vec3<f32>(1.0, 0.94, 0.78), near_sun * 0.6);
            var cc = select(select(lo, mid, tone > 0.25), hi, tone > 0.75);
            cc = mix(cc * g.cloud_ink.rgb, horizon, haze * 0.5);
            col = mix(col, cc, smoothstep(0.012, 0.08, d.y));
            open *= 1.0 - smoothstep(0.012, 0.08, d.y);
        }
    }

    // --- far-off birds: a few small flocks of pixel silhouettes crossing low
    // in the sky by day, each bird five sky pixels across, flapping. They
    // are laid out round the horizon in whole sky pixels, so they keep their
    // shape as they go.
    let bird_day = smoothstep(0.2, 0.5, day);
    if (bird_day > 0.0 && d.y > 0.02 && d.y < 0.6) {
        let cells = floor(TAU / alpha);
        let pu = floor((atan2(d.z, d.x) + PI) / alpha);
        let pv = floor(asin(clamp(d.y, -1.0, 1.0)) / alpha);
        for (var k = 0; k < BIRD_FLOCKS; k++) {
            let fk = f32(k);
            let h1 = hash12(vec2<f32>(fk, 31.0));
            let h2 = hash12(vec2<f32>(fk, 47.0));
            let way = select(-1.0, 1.0, h2 > 0.5);
            // each flock is there for a few seconds, fading in and out, then
            // gone a while, and comes back somewhere else
            let every = BIRD_EVERY * (0.7 + 0.6 * h2);
            let turn = (t + h1 * every) / every;
            let since = fract(turn) * every;
            let seen = smoothstep(0.0, 1.5, since) * (1.0 - smoothstep(BIRD_STAY - 2.5, BIRD_STAY, since));
            if (seen <= 0.0) {
                continue;
            }
            let hc = hash12(vec2<f32>(fk + 0.5, floor(turn)));
            let cu = floor(fract(hc + way * since * BIRD_SPEED * (0.7 + 0.6 * h2) / TAU) * cells);
            let cv = floor((BIRD_LOW + (BIRD_HIGH - BIRD_LOW) * hash12(vec2<f32>(fk + 9.5, floor(turn))) + 0.01 * sin(t * 0.11 + fk * 2.3)) / alpha);
            var du = pu - cu;
            du = du - cells * floor(du / cells + 0.5);
            let dv = pv - cv;
            if (abs(du) > 40.0 || abs(dv) > 24.0) {
                continue;
            }
            let count = 2 + i32(floor(h1 * 4.0));
            for (var b = 0; b < count; b++) {
                // a loose V, its point leading
                let arm = f32((b + 1) / 2);
                let side = select(-1.0, 1.0, b % 2 == 0);
                let hb = hash12(vec2<f32>(fk * 7.0 + f32(b), 71.0));
                let ox = -way * (arm * 7.0 + floor(hb * 3.0));
                let oy = side * arm * 3.0 + floor(hb * 2.0 + 0.5 * sin(t * 0.5 + hb * 9.0));
                let lx = i32(du - ox) + 2;
                let ly = i32(dv - oy) + 1;
                if (lx < 0 || lx > 4 || ly < 0 || ly > 2) {
                    continue;
                }
                // wings up, level, down, level
                let beat = i32(floor(t * BIRD_FLAP + hb * 4.0)) % 4;
                var rows = vec3<u32>(4u, 10u, 17u);
                if (beat == 1 || beat == 3) {
                    rows = vec3<u32>(4u, 27u, 0u);
                }
                if (beat == 2) {
                    rows = vec3<u32>(17u, 14u, 0u);
                }
                if (((rows[ly] >> u32(lx)) & 1u) == 1u) {
                    let ink = mix(BIRD_INK, horizon, 0.25);
                    col = mix(col, ink, BIRD_DARK * bird_day * seen * smoothstep(0.02, 0.06, d.y));
                    open *= 1.0 - BIRD_DARK * bird_day * seen * smoothstep(0.02, 0.06, d.y);
                }
            }
        }
    }

    // One short, pixel-wide meteor in an occasional clear night sky.
    if (day < 0.25 && d.y > 0.16 && g.water.y < 0.5) {
        let cycle = floor(t / 155.0);
        let h = hash41(cycle + 809.0);
        let since = t - cycle * 155.0 - (21.0 + h.x * 110.0);
        if (since >= 0.0 && since < 1.15) {
            let way = select(-1.0, 1.0, h.y > 0.5);
            let heading = h.z * TAU - PI + way * since * 0.23;
            let altitude = 0.36 + h.w * 0.51 - since * 0.085;
            let du = atan2(d.z, d.x) - heading;
            let x = round(du / alpha - floor(du / TAU + 0.5) * (TAU / alpha));
            let y = round((asin(d.y) - altitude) / alpha);
            let tail = -x * way;
            let steps = clamp(round(0.045 / alpha), 5.0, 16.0);
            if (tail >= 0.0 && tail <= steps && y == round(tail * 0.37)) {
                let glow = (1.0 - tail / (steps + 1.0)) * (1.0 - smoothstep(0.72, 1.15, since));
                col = mix(col, vec3<f32>(0.78, 0.87, 1.0), glow * open * (1.0 - smoothstep(0.11, 0.25, day)));
            }
        }
    }

    // overcast (g.water.y, the weather): the sky is all cloud, grey in flat
    // bands up from the haze, mottled darker where the cloud is thick; the
    // sun, the moon and the stars are lost behind it
    if (g.water.y > 0.0) {
        let k = floor(smoothstep(0.0, 0.7, clamp(d.y, 0.0, 1.0)) * 5.0 + 0.5) / 5.0;
        var grey = mix(g.fog_color.rgb, g.sky_color.rgb, k * 0.7);
        if (d.y > 0.012) {
            let across = d.xz / (d.y + 0.18);
            let n1 = fbm(across * 2.2 + vec2<f32>(t * 0.03, t * 0.012));
            grey = grey * (1.0 - 0.08 * step(0.5, n1) - 0.07 * step(0.62, n1));
        }
        col = mix(col, grey * mix(vec3<f32>(1.0), g.cloud_ink.rgb, k), g.water.y);
        open *= 1.0 - g.water.y;
    }
    // The water over you hides the sky.
    col = mix(col, g.fog_color.rgb, g.water.x);
    open *= 1.0 - g.water.x;
    return vec4<f32>(col, open);
}
