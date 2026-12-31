# Cave audit

- build: `2801` (2026122801)
- pid: 21536
- saves: `C:\Users\User\AppData\Local\Temp\opencode\cave-audit-2801\saves`
- started: 2026-12-31T05:46:49
- samples: every 0.5s

| family | RVA | size | verdict | state | protect | first non-zero |
|---|---:|---:|---|---:|---:|---|
| `header_slack` | 0x318 | 0xe8 | zero | 4096 | 2 | - |
| `text_padding` | 0x2dcd4d0 | 0xb30 | zero | 4096 | 32 | - |
| `data_padding` | 0x2e68770 | 0x890 | zero | 4096 | 4 | - |
| `rdata_block` | 0x3745391 | 0x787 | zero | 4096 | 2 | - |
| `rdata_markers` | 0x37446f8 | 0x140 | zero | 4096 | 2 | - |
| `rdata_gradient` | 0x3895b3f | 0x2b9 | zero | 4096 | 2 | - |
| `rdata_tp_player_stub` | 0x3895ec0 | 0x180 | zero | 4096 | 2 | - |
| `rdata_potlings` | 0x39b4878 | 0x3cc | zero | 4096 | 2 | - |
| `rdata_back_stub` | 0x39b4573 | 0x303 | zero | 4096 | 2 | - |
| `rdata_back_data` | 0x3895e00 | 0xc0 | zero | 4096 | 2 | - |
| `rdata_tp_player_data` | 0x3a18fd0 | 0x30 | zero | 4096 | 2 | - |
| `rdata_summon_table` | 0x372e238 | 0x1f4 | zero | 4096 | 2 | - |
| `pdata_padding` | 0x3acd960 | 0x6a0 | zero | 4096 | 2 | - |
| `rdata_padding` | 0x372de5c | 0x130 | zero | 4096 | 2 | - |
| `xdata_padding` | 0x3d05de4 | 0x21c | zero | 4096 | 2 | - |
| `bss_head` | 0x3d06a40 | 0x5c0 | zero | 4096 | 4 | - |
| `bss_nv_state` | 0x3d06a00 | 0x40 | zero | 4096 | 4 | - |
| `idata_padding` | 0x3d0c2fc | 0xd04 | zero | 4096 | 2 | - |
| `tls_padding` | 0x3d0d010 | 0x1f0 | zero | 4096 | 8 | - |
| `rsrc_padding` | 0x3d1c580 | 0x80 | zero | 4096 | 2 | - |
| `reloc_padding` | 0x3d3b61c | 0x1e4 | zero | 4096 | 2 | - |
| `reloc_tail` | 0x3d3b800 | 0x800 | zero | 4096 | 2 | - |
| `rdata_chat_notice` | 0x37488d8 | 0x140 | zero | 4096 | 2 | - |
