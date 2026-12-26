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
