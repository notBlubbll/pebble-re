// extracted bytes 0x21a2bfd..0x21b7fa2 of Pebble.exe
ngth(pc) * 0.4));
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
terrain// Pebble's sky: Beta's day cycle and horizon fog band, drawn as pixel art.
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
colorstruct Globals {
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
// Untextured coloured geometry in the world: the block selection outline.

@group(0) @binding(0) var<uniform> g: Globals;

struct In {
    @location(0) pos: vec3<f32>,
    @location(1) color: vec4<f32>,
};

struct Out {
    @builtin(position) clip: vec4<f32>,
    @location(0) color: vec4<f32>,
    @location(1) wpos: vec3<f32>,
};

@vertex
fn vs(v: In) -> Out {
    var o: Out;
    o.clip = g.view_proj * vec4<f32>(v.pos, 1.0);
    // (a hair nearer than the faces it outlines; depth is reversed, nearer
    // is greater: camera.rs)
    o.clip.z = o.clip.z + 0.00002 * o.clip.w;
    o.color = v.color;
    o.wpos = v.pos;
    return o;
}

// 4x4 ordered dither threshold, 0..1
fn bayer4(c: vec2<f32>) -> f32 {
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    let x = u32(c.x) & 3u;
    let y = u32(c.y) & 3u;
    return (m[y * 4u + x] + 0.5) / 16.0;
}

@fragment
fn fs(in: Out) -> @location(0) vec4<f32> {
    if (outside_room(in.wpos)) { discard; }
    return in.color;
}

// The mask stores only the strongest visible shaft at each screen pixel.
@fragment
fn fs_shaft_coverage(in: Out) -> @location(0) f32 {
    if (outside_room(in.wpos)) { discard; }
    return in.color.a;
}

@vertex
fn vs_screen(@builtin(vertex_index) i: u32) -> @builtin(position) vec4<f32> {
    let xy = vec2<f32>(f32((i << 1u) & 2u), f32(i & 2u));
    return vec4<f32>(xy * 2.0 - 1.0, 0.0, 1.0);
}

@group(1) @binding(0) var shaft_mask: texture_2d<f32>;

@fragment
fn fs_shaft_tint(@builtin(position) pixel: vec4<f32>) -> @location(0) vec4<f32> {
    let coverage = textureLoad(shaft_mask, vec2<i32>(pixel.xy), 0).r;
    if (coverage == 0.0) { discard; }
    let step = 0.012;
    let opacity = floor(coverage / step + bayer4(floor(pixel.xy / 3.0))) * step;
    return vec4<f32>(1.0, 242.0 / 255.0, 196.0 / 255.0, opacity);
}

"
(
opaquevsfs_opaquecutoutfs_cutouttransfs_transfarfs_farglowfs_glowvs_fullfs_skyfs
portal layout
pr B
r B
portal ripplesfs_portal
sky layout
s B
0s B


sky upfs_shaft_coveragesunlight tintvs_screenfs_shaft_tintfs_sky_uppost layoutpost uniformslinear clamp// The last pass over the world: camera motion blur, the heat haze, and the
// look of being under water.
//
// Motion blur: the world was drawn into `scene`; each pixel finds where it was
// on screen last frame (from the depth and last frame's camera) and is smeared
// along that path. Only the camera's motion counts, so a still camera gives
// the untouched, crisp image.
//
// Heat haze: the air ripples as it does over something hot, the ripples
// rising. Over lava (or magma's cracks) anywhere in view it shimmers, however
// far off: the world marks its hot pixels in the scene's alpha (terrain.wgsl's
// heat_mark), and the heat rises from them up the screen. Near lava the
// whole picture ripples, and its colours warm a little. The ripples hang in
// the directions you look, not on the screen, so turning doesn't drag them.

struct Post {
    inv_cur: mat4x4<f32>,
    prev: mat4x4<f32>,
    // x: share of the frame's motion to smear, y: longest smear in pixels,
    // z: heat haze 0..1, w: seconds
    params: vec4<f32>,
    // w, h, 1/w, 1/h
    size: vec4<f32>,
    // x: how far the camera is under water, 0..1
    water: vec4<f32>,
    // x, y: 1 / the target's size; z: scene pixels to one of the target's
    // (under 1 when the Graphics option draws the world smaller: `size` is
    // the scene's then, and it is scaled up here)
    out_size: vec4<f32>,
};

@group(0) @binding(0) var<uniform> u: Post;
@group(0) @binding(1) var scene: texture_2d<f32>;
@group(0) @binding(2) var depth: texture_depth_2d;
@group(0) @binding(3) var samp: sampler;

// how far the haze moves a pixel at its strongest, in pixels on a screen 540
// pixels tall (more on a taller one, the same share of the screen): a gentle
// waver, not a wobble
const HAZE_PX: f32 = 1.6;
// how fast its ripples rise, in screen heights a second
const HAZE_RISE: f32 = 0.09;
// how much warmer the picture gets at its hottest (more toward the edges)
const HAZE_WARM: f32 = 0.22;
// the scene's alpha at a hot pixel is at most this (terrain.wgsl's HOT_ALPHA)
const HOT_ALPHA: f32 = 0.25;
// the shimmer over lava in view: how far up the screen its heat rises (a
// share of the screen's height), in how many steps, and how strong it is
// beside the full haze of standing by lava
const RISE: f32 = 0.09;
const RISE_TAPS: i32 = 6;
const SHIMMER: f32 = 0.6;

// Under water the picture turns a deep blue (its reds go first, as in the
// sea: what each channel keeps, and the blue that comes in), and darkens
// toward the edges into the deep: from this far out (0 the middle, 1 a
// corner), this strongly, to this colour.
const WATER_KEEP: vec3<f32> = vec3<f32>(0.5, 0.8, 1.0);
const WATER_ADD: vec3<f32> = vec3<f32>(0.0, 0.025, 0.07);
const WATER_EDGE_FROM: f32 = 0.3;
// how far the picture sways under water, as a share of the screen
const WATER_SWAY: f32 = 0.0014;
const WATER_EDGE: f32 = 0.72;
const WATER_EDGE_COL: vec3<f32> = vec3<f32>(0.0, 0.025, 0.09);

fn under_water(c: vec3<f32>, uv: vec2<f32>, k: f32) -> vec3<f32> {
    // (a book world's water, by its colour in water.yzw: what it keeps and
    // what it brings is that colour, not the sea's blue)
    let ink = u.water.yzw;
    let own = dot(ink, vec3<f32>(1.0)) > 0.0;
    let keep = select(WATER_KEEP, vec3<f32>(0.35) + ink * 0.65, own);
    let add = select(WATER_ADD, ink * 0.06, own);
    let edge = select(WATER_EDGE_COL, ink * 0.08, own);
    let col = mix(c, c * keep + add, k);
    let wide = vec2<f32>(u.size.x * u.size.w, 1.0);
    let r = length((uv - vec2<f32>(0.5)) * wide) / length(0.5 * wide);
    let v = smoothstep(WATER_EDGE_FROM, 1.0, r);
    return mix(col, edge, v * v * WATER_EDGE * k);
}

struct VOut {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs(@builtin(vertex_index) i: u32) -> VOut {
    let x = f32((i << 1u) & 2u);
    let y = f32(i & 2u);
    var o: VOut;
    o.pos = vec4<f32>(x * 2.0 - 1.0, 1.0 - y * 2.0, 0.0, 1.0);
    o.uv = vec2<f32>(x, y);
    return o;
}

// The way you look through the point `uv` on the screen, in the world.
fn ray(uv: vec2<f32>) -> vec3<f32> {
    let r = u.inv_cur * vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, 0.5, 1.0);
    return normalize(r.xyz / r.w);
}

// How far the haze moves the pixel at `uv`, in uv: wavy bands that rise and
// sway from side to side. They hang on the way you look (round the horizon
// in whole turns, so they meet themselves behind you, and up and down),
// strongest low on the screen, where the heat comes up from.
fn haze(uv: vec2<f32>, heat: f32) -> vec2<f32> {
    let t = u.params.w;
    let d = ray(uv);
    let around = atan2(d.x, d.z);
    let up = asin(clamp(d.y, -1.0, 1.0)) - t * HAZE_RISE * 1.2;
    // long, slow bands: few of them across the view, so it wavers gently
    let sway = sin(up * 24.0 + sin(around * 5.0 + t * 1.0) * 1.2) + 0.4 * sin(up * 41.0 - around * 8.0 + t * 1.6);
    let lift = 0.35 * sin(around * 13.0 + up * 16.0 + t * 1.3);
    let px = HAZE_PX * u.size.y / 540.0 * heat * mix(0.45, 1.0, uv.y);
    return vec2<f32>(sway, lift) * px * u.size.zw;
}

// How hot the air in front of the pixel at `px` is from hot things in view:
// the hottest of the pixels a little way below it, the nearer the more.
fn heat_in_view(px: vec2<i32>) -> f32 {
    let bottom = i32(u.size.y) - 1;
    let step = max(i32(u.size.y * RISE / f32(RISE_TAPS)), 1);
    var h = 0.0;
    for (var k = 0; k <= RISE_TAPS; k = k + 1) {
        let a = textureLoad(scene, vec2<i32>(px.x, min(px.y + k * step, bottom)), 0).a;
        h = max(h, clamp(1.0 - a / HOT_ALPHA, 0.0, 1.0) * (1.0 - f32(k) / f32(RISE_TAPS + 1)));
    }
    return h;
}

// The hot air's tint: a touch warmer, more so toward the screen's edges.
fn warm(c: vec3<f32>, uv: vec2<f32>, heat: f32) -> vec3<f32> {
    let k = clamp(heat * HAZE_WARM * (0.5 + length(uv - vec2<f32>(0.5))), 0.0, 1.0);
    return mix(c, c * vec3<f32>(1.12, 0.94, 0.80) + vec3<f32>(0.05, 0.015, 0.0), k);
}

// How far to smear the pixel at `px` (`uv` on screen), in uv, zero for not
// at all: its path across the screen since last frame, times the share to
// smear, no longer than the longest smear.
fn smear(px: vec2<i32>, uv: vec2<f32>) -> vec2<f32> {
    if (u.params.x <= 0.0) {
        return vec2<f32>(0.0);
    }
    let d = textureLoad(depth, px, 0);
    // the sky (nothing drawn there: the far plane) is never smeared: it
    // hangs round the camera, so walking moved it a little each frame and
    // its smear came and went as a jitter (the user, Dec 4)
    // (depth is reversed: the far plane is 0, camera.rs)
    if (d <= 0.00001) {
        return vec2<f32>(0.0);
    }
    let wp = u.inv_cur * vec4<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, d, 1.0);
    let p = wp.xyz / wp.w;
    let pc = u.prev * vec4<f32>(p, 1.0);
    if (pc.w <= 0.001) {
        return vec2<f32>(0.0);
    }
    let puv = vec2<f32>(pc.x / pc.w * 0.5 + 0.5, 0.5 - pc.y / pc.w * 0.5);
    var v = (uv - puv) * u.params.x;
    let len_px = length(v * u.size.xy);
    // tiny motion: keep the pixels crisp
    if (len_px < 0.75) {
        return vec2<f32>(0.0);
    }
    if (len_px > u.params.y) {
        v = v * (u.params.y / len_px);
    }
    return v;
}

@fragment
fn fs(in: VOut) -> @location(0) vec4<f32> {
    let px = vec2<i32>(in.pos.xy * u.out_size.z);
    let at = in.pos.xy * u.out_size.xy;
    let heat = u.params.z;
    let ripple = max(heat, heat_in_view(px) * SHIMMER);
    // where this pixel's colour comes from: right here, or a little off in the haze
    var uv = at;
    var col = textureLoad(scene, px, 0).rgb;
    if (u.out_size.z < 0.999) {
        // a smaller scene scaled up: each of its pixels keeps a flat middle
        // and only its edges blend, so the pixel art stays crisp at any size
        let t = at * u.size.xy;
        let f = fract(t);
        let k = 1.0 / u.out_size.z;
        let s = clamp(f * k, vec2<f32>(0.0), vec2<f32>(0.5)) + clamp((f - vec2<f32>(1.0)) * k + vec2<f32>(0.5), vec2<f32>(0.0), vec2<f32>(0.5));
        uv = (floor(t) + s) * u.size.zw;
        col = textureSampleLevel(scene, samp, uv, 0.0).rgb;
    }
    if (ripple > 0.0) {
        uv = at + haze(at, ripple);
        col = textureSampleLevel(scene, samp, uv, 0.0).rgb;
    }
    if (u.water.x > 0.0) {
        // under water the picture sways: slow swells crossed by quicker ripples
        let t = u.params.w;
        let sway = vec2<f32>(
            sin(uv.y * 24.0 + t * 1.9) + 0.5 * sin(uv.y * 9.0 - t * 1.1),
            cos(uv.x * 18.0 + t * 1.5) + 0.5 * sin(uv.x * 7.0 + t * 0.9));
        uv = clamp(uv + sway * WATER_SWAY * u.water.x, vec2<f32>(0.001), vec2<f32>(0.999));
        col = textureSampleLevel(scene, samp, uv, 0.0).rgb;
    }
    let v = smear(px, at);
    if (v.x != 0.0 || v.y != 0.0) {
        // jittered taps along the path hide the banding of a few samples
        let jitter = fract(52.9829189 * fract(dot(in.pos.xy, vec2<f32>(0.06711056, 0.00583715))));
        let n = 10;
        var acc = col;
        for (var i = 0; i < n; i = i + 1) {
            let t = (f32(i) + jitter) / f32(n) - 0.5;
            acc = acc + textureSampleLevel(scene, samp, uv + v * t, 0.0).rgb;
        }
        col = acc / f32(n + 1);
    }
    if (heat > 0.0) {
        col = warm(col, at, heat);
    }
    if (u.water.x > 0.0) {
        col = under_water(col, at, u.water.x);
    }
    return vec4<f32>(col, 1.0);
}
crystal layoutfs_crystallines
?
recall still
B
w	
!
B
|	
"
B
	
)
B
	
<
PEBBLE_FRAMETIME
B
1
main bind 
 
1
B
7 L
B
 
B
	
 
B
	
f
 
