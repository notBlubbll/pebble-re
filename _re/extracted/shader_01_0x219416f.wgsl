// extracted bytes 0x219416f..0x219c606 of Pebble.exe
.rs). Each fragment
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
        let