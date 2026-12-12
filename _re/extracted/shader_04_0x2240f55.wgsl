// extracted bytes 0x2240f55..0x22422dd of Pebble.exe
tion buffer(wgpu internal) Indirect draw validation destination bind group layout(wgpu internal) Indirect draw validation source bind group
(wgpu internal) Indirect draw validation metadata buffer(wgpu internal) Indirect draw validation metadata bind group layout(wgpu internal) Indirect draw validation pass
%$B
t
%$B
t
^
@
%$B
t
`
2
%$B
t
#
6
%$B
t
U
assertion failed: limits.max_buffer_size <= u32::MAX as u64
%$B
t
H
	
(wgpu internal) Indirect draw validation source bind group layout(wgpu internal) Indirect draw validation pipeline layout/Users/gam0295/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/ash-0.38.0+1.3.281/src/extensions/khr/acceleration_structure.rs
+$B
1
	
%$B
t
'
%
%$B
t
?
R
%$B
t
+
%
%$B
t
/
*
%$B
t
Q
R
%$B
t
5
invalid mip level/Users/gam0295/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/wgpu-types-30.0.2/src/texture.rs
!-$B
d
p
,
!-$B
d
t
!-$B
d
u
assertion failed: [16, MAX_DATA_SIZE].contains(&data_size)
%$B
t
assertion failed: [32, 64, 128, 256].contains(&min_storage_buffer_offset_alignment)
%$B
t
assertion failed: buffer_size >= data_size
%$B
t
assertion failed: offset <= buffer_size - data_size
%$B
t
assertion failed: binding_size <= buffer_size
%$B
t
override supports_indirect_first_instance: bool;
override write_d3d12_special_constants: bool;

struct MetadataEntry {
    // bits 0..30 are an offset into `src`
    // bit 31 signifies that we are validating an indexed draw
    src_offset: u32,
    // bits 0..30 are an offset into `dst`
    // bit 30 is the most significant bit of `vertex_or_index_limit`
    // bit 31 is the most significant bit of `instance_limit`
    dst_offset: u32,
    vertex_or_index_limit: u32,
    instance_limit: u32,
}
const OFFSET_MASK: u32 = 0x3FFFFFFF;

struct MetadataRange {
    start: u32,
    count: u32,
}
var<immediate> metadata_range: MetadataRange;

@group(0) @binding(0)
var<storage, read> metadata: array<MetadataEntry>;
@group(1) @binding(0)
var<storage, read> src: array<u32>;
@group(2) @binding(0)
var<storage, read_write> dst: array<u32>;

fn is_bit_set(data: u32, index: u32) -> bool {
    return ((data >> index) & 1u) == 1u;
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) global_invocation_id: vec3u) {
    if global_invocation_id.x >= metadata_range.count { return; }

    let metadata = metadata[metadata_range.start + global_invocation_id.x];
    var failed = false;

    let is_indexed = is_bit_set(metadata.src_offset, 31);
    let src_base_offset = metadata.src_offset & OFFSET_MASK;
    let dst_base_offset = metadata.dst_offset & OFFSET_MASK;

    let first_vertex_or_index = src[src_base_offset + 2];
    let vertex_or_index_count = src[src_base_offset + 0];

    {
        let overflow_permitted = is_bit_set(metadata.dst_offset, 30);
        let sub_overflows = metadata.vertex_or_index_limit < first_vertex_or_index;
        failed |= sub_overflows && !overflow_permitted;
        let vertex_or_index_limit = metadata.vertex_or_index_limit - first_vertex_or_index;
        failed |= vertex_or_index_limit < vertex_or_index_count;
    }

    let first_instance = src[src_base_offset + 3 + u32(is_indexed)];
    let instance_count = src[src_base_offset + 1];

    {
        let overflow_permitted = is_bit_set(metadata.dst_offset, 31);
        let sub_overflows = metadata.instance_limit < first_instance;
        failed |= sub_overflows && !overflow_permitted;
        let instance_limit = metadata.instance_limit - first_instance;
        failed |= instance_limit < instance_count;
    }

    if !supports_indirect_first_instance {
        failed |= first_instance != 0u;
    }

    let dst_offset = select(0u, 3u, write_d3d12_special_constants);
    if failed {
        if write_d3d12_special_constants {
            dst[dst_base_offset + 0] = 0u;
            dst[dst_base_offset + 1] = 0u;
            dst[dst_base_offset + 2] = 0u;
        }
        dst[dst_base_offset + dst_offset + 0] = 0u;
        dst[dst_base_offset + dst_offset + 1] = 0u;
        dst[dst_base_offset + dst_offset + 2] = 0u;
        dst[dst_base_offset + dst_offset + 3] = 0u;
        if (is_indexed) {
            dst[dst_base_offset + dst_offset + 4] = 0u;
        }
    } else {
        if write_d3d12_special_constants {
            dst[dst_base_offset + 0] = src[src_base_offset + 2 + u32(is_indexed)];
            dst[dst_base_offset + 1] = src[src_base_offset + 3 + u32(is_indexed)];
            dst[dst_base_offset + 2] = 0u;
        }
        dst[dst_base_offset + dst_offset + 0] = src[src_base_offset + 0];
        dst[dst_base_offset + dst_offset + 1] = src[src_base_offset + 1];
        dst[dst_base_off