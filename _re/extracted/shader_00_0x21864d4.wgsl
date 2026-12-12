// extracted bytes 0x21864d4..0x218785c of Pebble.exe
EPS;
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
                pos.y = pos.y + sin(t 