# Cave audit

- build: `2801` (2026122801)
- pid: 28860
- saves: `C:\Users\User\AppData\Local\Temp\opencode\2801-ladder\saves-patched-audit-1798700343`
- started: 2026-12-31T07:59:40
- samples: every 1.0s

| family | RVA | size | verdict | state | protect | first non-zero |
|---|---:|---:|---|---:|---:|---|
| `header_slack` | 0x318 | 0xe8 | zero | 4096 | 64 | - |
| `text_padding` | 0x2dcd4d0 | 0xb30 | non-zero | 4096 | 64 | +0xb0 `554889e55356574154415541` at 07:59:34.464 |
| `data_padding` | 0x2e68770 | 0x890 | non-zero | 4096 | 64 | +0x50 `41807b02010f85250000008b` at 07:59:34.464 |
| `rdata_block` | 0x3745391 | 0x787 | non-zero | 4096 | 64 | +0x257 `56574883ff020f82b9010000` at 07:59:34.464 |
| `rdata_markers` | 0x37446f8 | 0x140 | non-zero | 4096 | 64 | +0x0 `880000000000000080012700` at 07:59:34.464 |
| `rdata_gradient` | 0x3895b3f | 0x2b9 | non-zero | 4096 | 64 | +0x0 `c7442470000000000fb68424` at 07:59:34.464 |
| `rdata_tp_player_stub` | 0x3895ec0 | 0x180 | zero | 4096 | 64 | - |
| `rdata_potlings` | 0x39b4878 | 0x3cc | non-zero | 4096 | 64 | +0x0 `554889e55356574881ec8800` at 07:59:34.464 |
| `rdata_back_stub` | 0x39b4573 | 0x303 | non-zero | 4096 | 64 | +0x0 `84c00f85b60200004883ff05` at 07:59:34.464 |
| `rdata_back_data` | 0x3895e00 | 0xc0 | non-zero | 4096 | 64 | +0x38 `c2a7614261636b20746f2077` at 07:59:34.464 |
| `rdata_tp_player_data` | 0x3a18fd0 | 0x30 | zero | 4096 | 2 | - |
| `rdata_summon_table` | 0x372e238 | 0x1f4 | non-zero | 4096 | 64 | +0xb `0a00736e65616b5f626f6d62` at 07:59:34.464 |
| `pdata_padding` | 0x3acd960 | 0x6a0 | non-zero | 4096 | 64 | +0x70 `803e2e7405803e2f75514c8d` at 07:59:34.464 |
| `rdata_padding` | 0x372de5c | 0x130 | non-zero | 4096 | 64 | +0x0 `0700676f646d6f6465000000` at 07:59:34.465 |
| `xdata_padding` | 0x3d05de4 | 0x21c | non-zero | 4096 | 64 | +0x0 `e8b762e0fd4885d274654889` at 07:59:34.465 |
| `bss_head` | 0x3d06a40 | 0x5c0 | zero | 4096 | 4 | - |
| `bss_nv_state` | 0x3d06a00 | 0x40 | zero | 4096 | 4 | - |
| `idata_padding` | 0x3d0c2fc | 0xd04 | non-zero | 4096 | 64 | +0x0 `488b836cbd01008b8b74bd01` at 07:59:34.465 |
| `tls_padding` | 0x3d0d010 | 0x1f0 | non-zero | 4096 | 64 | +0x0 `4883ff080f82810000008a06` at 07:59:34.465 |
| `rsrc_padding` | 0x3d1c580 | 0x80 | non-zero | 4096 | 64 | +0x0 `4883ff04724e8b060d202020` at 07:59:34.465 |
| `reloc_padding` | 0x3d3b61c | 0x1e4 | non-zero | 4096 | 64 | +0x0 `488b8424000001a080382e75` at 07:59:34.465 |
| `reloc_tail` | 0x3d3b800 | 0x800 | non-zero | 4096 | 64 | +0xec `41c78778bc010000000000e9` at 07:59:34.465 |
| `rdata_chat_notice` | 0x37488d8 | 0x140 | non-zero | 4096 | 64 | +0x6a `c74424780000ff0041b8b800` at 07:59:34.465 |
