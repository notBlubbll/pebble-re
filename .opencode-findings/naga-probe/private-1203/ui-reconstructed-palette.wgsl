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
// 2D interface: sprites from the atlas, tiles from the block array (item icons,
// flat-shaded 3D block icons), the font texture, and plain colour quads.
//
// Tiles, text and flat sprites use "sharp bilinear" sampling: every texel stays a crisp
// square, and only the screen pixel that straddles a texel edge is blended.
// At whole-number scales that is exactly nearest sampling; when an icon grows,
// tilts or swings, or the title splash turns, it moves smoothly instead of
// crawling a pixel at a time.

// the frame's globals: just the start of them, for the clock (cam_pos.w)
// and the screen's size (sky.yz, for the doll's void)
struct Globals {
    view_proj: mat4x4<f32>,
    inv_view_proj: mat4x4<f32>,
    cam_pos: vec4<f32>,
    fog_color: vec4<f32>,
    sky_color: vec4<f32>,
    sunrise: vec4<f32>,
    sun_dir: vec4<f32>,
    fog: vec4<f32>,
    params: vec4<f32>,
    extra: vec4<f32>,
    sky: vec4<f32>,
};

@group(0) @binding(0) var<uniform> g: Globals;
@group(0) @binding(1) var tiles: texture_2d_array<f32>;
@group(0) @binding(2) var samp: sampler;
@group(0) @binding(3) var atlas: texture_2d<f32>;
@group(0) @binding(4) var font: texture_2d<f32>;
@group(0) @binding(6) var material_atlas: texture_2d<f32>;

struct UIn {
    @location(0) pos: vec2<f32>,
    @location(1) uv: vec2<f32>,
    @location(2) layer: u32,
    @location(3) color: vec4<f32>,
};

struct UOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) @interpolate(flat) layer: u32,
    @location(2) color: vec4<f32>,
};

@vertex
fn vs(v: UIn) -> UOut {
    var o: UOut;
    o.clip = vec4<f32>(v.pos, 0.0, 1.0);
    o.uv = v.uv;
    o.layer = v.layer;
    o.color = v.color;
    return o;
}

struct Taps {
    i: vec2<i32>,
    f: vec2<f32>,
};

// Where to take the four texels, and how to weight them.
fn sharp_taps(uv: vec2<f32>, duv: vec2<f32>, size: vec2<f32>) -> Taps {
    let p = uv * size;
    let w = max(duv * size, vec2<f32>(1e-4));
    let seam = floor(p + 0.5);
    let q = seam + clamp((p - seam) / w, vec2<f32>(-0.5), vec2<f32>(0.5)) - 0.5;
    let base = floor(q);
    var t: Taps;
    t.i = vec2<i32>(base);
    t.f = q - base;
    return t;
}

// Blend in premultiplied alpha so clear texels never bleed a dark fringe.
fn premul(c: vec4<f32>) -> vec4<f32> {
    return vec4<f32>(c.rgb * c.a, c.a);
}

fn unpremul(c: vec4<f32>) -> vec4<f32> {
    if (c.a <= 0.0) {
        return vec4<f32>(0.0);
    }
    return vec4<f32>(c.rgb / c.a, c.a);
}

fn tile_at(c: vec2<i32>, layer: i32) -> vec4<f32> {
    let n = vec2<i32>(textureDimensions(tiles));
    return premul(textureLoad(tiles, clamp(c, vec2<i32>(0), n - vec2<i32>(1)), layer, 0));
}

fn atlas_at(c: vec2<i32>) -> vec4<f32> {
    let n = vec2<i32>(textureDimensions(atlas));
    return premul(textureLoad(atlas, clamp(c, vec2<i32>(0), n - vec2<i32>(1)), 0));
}

fn atlas_sharp(uv: vec2<f32>, duv: vec2<f32>) -> vec4<f32> {
    let k = sharp_taps(uv, duv, vec2<f32>(textureDimensions(atlas)));
    let a = mix(atlas_at(k.i), atlas_at(k.i + vec2<i32>(1, 0)), k.f.x);
    let b = mix(atlas_at(k.i + vec2<i32>(0, 1)), atlas_at(k.i + vec2<i32>(1, 1)), k.f.x);
    return unpremul(mix(a, b, k.f.y));
}

fn font_at(c: vec2<i32>) -> vec4<f32> {
    let n = vec2<i32>(textureDimensions(font));
    return premul(textureLoad(font, clamp(c, vec2<i32>(0), n - vec2<i32>(1)), 0));
}

fn tile_sharp(uv: vec2<f32>, duv: vec2<f32>, layer: i32) -> vec4<f32> {
    let k = sharp_taps(uv, duv, vec2<f32>(textureDimensions(tiles)));
    let a = mix(tile_at(k.i, layer), tile_at(k.i + vec2<i32>(1, 0), layer), k.f.x);
    let b = mix(tile_at(k.i + vec2<i32>(0, 1), layer), tile_at(k.i + vec2<i32>(1, 1), layer), k.f.x);
    return unpremul(mix(a, b, k.f.y));
}

fn font_sharp(uv: vec2<f32>, duv: vec2<f32>) -> vec4<f32> {
    let k = sharp_taps(uv, duv, vec2<f32>(textureDimensions(font)));
    let a = mix(font_at(k.i), font_at(k.i + vec2<i32>(1, 0)), k.f.x);
    let b = mix(font_at(k.i + vec2<i32>(0, 1)), font_at(k.i + vec2<i32>(1, 1)), k.f.x);
    return unpremul(mix(a, b, k.f.y));
}

// 4x4 ordered dither threshold, 0..1
fn bayer4(c: vec2<f32>) -> f32 {
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    let x = u32(c.x) & 3u;
    let y = u32(c.y) & 3u;
    return (m[y * 4u + x] + 0.5) / 16.0;
}

// The hurt vignette over the whole screen (uv 0..1 across it): strongest in
// the corners, stepped into a few levels and dithered between them in
// squares of about 1/300 of the screen's height, like the sky.
fn vignette(uv: vec2<f32>, duv: vec2<f32>, col: vec4<f32>) -> vec4<f32> {
    let screen = 1.0 / max(duv, vec2<f32>(1e-6));
    let px = max(round(screen.y / 300.0), 2.0);
    let cell = floor(uv * screen / px);
    let c = ((cell + 0.5) * px / screen) * 2.0 - 1.0;
    let r = length(c * vec2<f32>(1.0, 0.8));
    let edge = smoothstep(0.62, 1.4, r);
    let s = clamp(edge * (0.35 + 0.65 * col.a) * col.a * 1.5, 0.0, 0.7);
    let steps = 5.0;
    let q = floor(s * steps + bayer4(cell)) / steps;
    if (q <= 0.0) {
        discard;
    }
    return vec4<f32>(col.rgb, q);
}

// Is the texel under `uv` one marked to glow (alpha 254), and which is it?
struct Mark {
    on: bool,
    at: vec2<i32>,
};

fn glow_mark(uv: vec2<f32>, layer: u32) -> Mark {
    var m: Mark;
    var a = 0.0;
    if (layer == 0xFFFFu || layer == 0xFFFCu) {
        let n = vec2<i32>(textureDimensions(atlas));
        m.at = clamp(vec2<i32>(floor(uv * vec2<f32>(n))), vec2<i32>(0), n - vec2<i32>(1));
        a = textureLoad(atlas, m.at, 0).a;
    } else if (layer < 0xFFFBu) {
        let n = vec2<i32>(textureDimensions(tiles));
        m.at = clamp(vec2<i32>(floor(uv * vec2<f32>(n))), vec2<i32>(0), n - vec2<i32>(1));
        a = textureLoad(tiles, m.at, i32(layer), 0).a;
    }
    m.on = abs(a - 254.0 / 255.0) < 0.002;
    return m;
}

@fragment
fn fs(in: UOut) -> @location(0) vec4<f32> {
    // derivatives must be taken before any branching
    let duv = fwidth(in.uv);
    // the top bit draws the texture in one colour: its lights and darks kept,
    // its hue swapped for the vertex colour (the radial menu's blueprints)
    let mono = (in.layer & 0x80000000u) != 0u;
    // the next bit draws just the texture's shape, in the vertex colour (a
    // gleam laid over polished armor on the character)
    let shape = (in.layer & 0x40000000u) != 0u;
    // and the next: a trim's glow (render::UI_GLOW)
    let glows = (in.layer & 0x20000000u) != 0u;
    // (and the next: the enchanted glimmer, rareloot::UI_GLIMMER)
    let glim = (in.layer & 0x04000000u) != 0u;
    let trim_only = (in.layer & 0x02000000u) != 0u;
    // (a soul's two kinds, 4 and 5: a third bit, read only where no trim
    // glows: rareloot::UI_GLIMMER_SOUL)
    let glimmer_kind = ((in.layer >> 23u) & 3u) | select(0u, ((in.layer >> 17u) & 1u) << 2u, !glows);
    let finish = (in.layer & 0x00400000u) != 0u;
    let armor_accent = (in.layer & 0x00200000u) != 0u;
    let trim_palette = (in.layer >> 17u) & 15u;
    let layer = in.layer & 0x0001FFFFu;
    // (with mono: the pale texels, a book's pages, keep their own colour)
    let cover = (in.layer & 0x08000000u) != 0u;
    // (a tool or armour of a material: only its metal, the grey of it, takes the colour)
    let metal = (in.layer & 0x10000000u) != 0u;
    if (layer == 0xFFFBu) {
        return vignette(in.uv, duv, in.color);
    }
    var t: vec4<f32>;
    if (layer == 0xFFFFu) {
        t = textureSampleLevel(atlas, samp, in.uv, 0.0);
    } else if (layer == 0xFFFEu) {
        t = font_sharp(in.uv, duv);
    } else if (layer == 0xFFFDu) {
        t = vec4<f32>(1.0);
    } else if (layer == 0xFFFCu) {
        t = atlas_sharp(in.uv, duv);
    } else if (layer == 0xFFFAu) {
        t = textureSampleLevel(font, samp, in.uv, 0.0);
    } else if (layer >= 2048u) {
        let tile = layer - 2048u;
        let origin = vec2<u32>(tile % 128u, tile / 128u) * 16u;
        let within = vec2<u32>(clamp(in.uv * 16.0, vec2<f32>(0.0), vec2<f32>(15.999)));
        t = textureLoad(material_atlas, vec2<i32>(origin + within), 0);
    } else {
        t = tile_sharp(in.uv, duv, i32(layer));
    }
    var polished = false;
    let item_pixel = vec2<i32>(clamp(floor(in.uv * 16.0), vec2<f32>(0.0), vec2<f32>(15.0)));
    if (finish) {
        var exact = t;
        if (layer < 2048u) {
            exact = textureLoad(tiles, item_pixel, i32(layer), 0);
        }
        polished = exact.a > 0.0 && (u32(round(exact.r * 255.0)) & 1u) != 0u;
    }
    var c = t * in.color;
    // the doll wearing the Pebble Cape: the void in the texel's shape, a
    // touch darker or lighter by its face's shade (render::UI_VOID; that bit
    // is a glimmer's kind only with a glimmer)
    if ((in.layer & 0x01000000u) != 0u && !glim) {
        if (t.a < 0.5) {
            discard;
        }
        if (abs(t.a - 253.0 / 255.0) < 0.002) {
            return vec4<f32>(t.rgb * (0.55 + 0.45 * in.color.r), 1.0);
        }
        let unit = max(2.0, floor(g.sky.z / 270.0));
        let rgb = void_skin_specks(in.clip.xy, unit, g.sky.z * 0.5 / 0.70021, g.cam_pos.w, vec2<f32>(0.0), vec2<f32>(0.0));
        return vec4<f32>(void_skin_face(rgb, in.color.r), 1.0);
    }
    if (shape) {
        if (finish && !polished) {
            discard;
        }
        c = vec4<f32>(in.color.rgb, step(0.5, t.a) * in.color.a);
    }
    var luminous = false;
    if (glows) {
        let m = glow_mark(in.uv, layer);
        luminous = m.on;
        if (trim_only && !m.on) {
            discard;
        }
        if (m.on) {
            if (shape) {
                discard;
            }
            // at full brightness, whatever the face's shade
            c = vec4<f32>(trim_shimmer(t.rgb, m.at, g.cam_pos.w, trim_palette), t.a * in.color.a);
        }
    }
    if (mono && !luminous) {
        let l = dot(t.rgb, vec3<f32>(0.299, 0.587, 0.114));
        let inked = in.color.rgb * clamp(0.66 + (l - 0.45) * 1.1, 0.3, 1.15);
        // (its dark outline stays dark: only what is lighter takes the colour)
        let pale = select(0.0, smoothstep(0.42, 0.5, l), cover);
        c = vec4<f32>(mix(mix(t.rgb, inked, smoothstep(0.085, 0.115, l)), t.rgb, pale), c.a);
    }
    // (both bits, render::UI_LIQUID: only what is not grey takes the
    // colour, a full bucket's liquid; its metal stays as drawn)
    let liquid = metal && cover && !mono;
    if (liquid && !luminous) {
        let hi = max(t.r, max(t.g, t.b));
        let lo = min(t.r, min(t.g, t.b));
        if (hi - lo >= 0.07) {
            let l = dot(t.rgb, vec3<f32>(0.299, 0.587, 0.114));
            c = vec4<f32>(in.color.rgb * clamp(0.55 + (l - 0.45) * 1.4, 0.15, 1.3), c.a);
        } else {
            c = vec4<f32>(t.rgb, c.a);
        }
    } else if (metal && !luminous) {
        let hi = max(t.r, max(t.g, t.b));
        let lo = min(t.r, min(t.g, t.b));
        if (select(hi - lo < 0.07, polished, finish)) {
            let l = dot(t.rgb, vec3<f32>(0.299, 0.587, 0.114));
            c = vec4<f32>(in.color.rgb * clamp(0.62 + (l - 0.5) * 1.3, 0.1, 1.25), c.a);
        } else {
            c = vec4<f32>(t.rgb, c.a);
        }
    }
    if (armor_accent && !shape && !luminous) {
        if (abs(t.a - 253.0 / 255.0) < 0.002) {
            let tone = max(t.r, max(t.g, t.b));
            c = vec4<f32>(in.color.rgb * clamp(0.62 + (tone - 0.5) * 1.3, 0.1, 1.25), c.a);
        } else {
            c = vec4<f32>(t.rgb, c.a);
        }
    }
    if (polished && !shape && !luminous) {
        // A narrow two-step highlight on the texture's own pixel grid.
        // Different sprites have different phases, like the normal twinkle.
        let phase = fract(g.cam_pos.w / 3.7 + f32(layer % 31u) * 0.071);
        let diagonal = f32(item_pixel.x + item_pixel.y);
        let dist = abs(diagonal - floor(phase * 46.0 - 8.0));
        let amount = select(0.0, 0.14, dist <= 2.0) + select(0.0, 0.18, dist <= 0.5);
        let highlight = min(c.rgb * 0.76 + vec3<f32>(0.48, 0.47, 0.46), vec3<f32>(1.0));
        c = vec4<f32>(mix(c.rgb, highlight, amount), c.a);
    }
    if (glim && t.a > 0.5) {
        var n = vec2<f32>(textureDimensions(tiles));
        if (layer == 0xFFFFu || layer == 0xFFFCu) {
            n = vec2<f32>(textureDimensions(atlas));
        }
        if (layer >= 2048u && layer < 0xFFFBu) { n = vec2<f32>(16.0); }
        c = vec4<f32>(magic_glimmer(c.rgb, in.uv * n, g.cam_pos.w, layer, glimmer_kind), c.a);
    }
    if (c.a < 0.004) {
        discard;
    }
    return c;
}
