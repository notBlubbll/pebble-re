# Cave audit

- build: `2301` (2026122301)
- pid: 16864
- saves: `C:\Users\User\AppData\Local\Temp\opencode\audit-2301\audit2301a\saves`
- started: 2026-12-23T17:40:59
- samples: every 0.5s

| family | RVA | size | verdict | state | protect | first non-zero |
|---|---:|---:|---|---:|---:|---|
| `header_slack` | 0x318 | 0xe8 | zero | 4096 | 2 | - |
| `text_padding` | 0x2626950 | 0x6b0 | zero | 4096 | 32 | - |
| `data_padding` | 0x26bf940 | 0xc0 | zero | 4096 | 4 | - |
| `rdata_block` | 0x2ed5319 | 0x787 | zero | 4096 | 2 | - |
| `rdata_markers` | 0x2718818 | 0x140 | zero | 4096 | 2 | - |
| `rdata_gradient` | 0x300743f | 0x2b9 | zero | 4096 | 2 | - |
| `rdata_tp_player_stub` | 0x30077c0 | 0x180 | zero | 4096 | 2 | - |
| `rdata_potlings` | 0x3127a08 | 0x3cc | zero | 4096 | 2 | - |
| `rdata_back_stub` | 0x3127703 | 0x303 | zero | 4096 | 2 | - |
| `rdata_back_data` | 0x3007700 | 0xc0 | zero | 4096 | 2 | - |
| `rdata_tp_player_data` | 0x318c810 | 0x130 | zero | 4096 | 2 | - |
| `rdata_summon_table` | 0x2e39690 | 0x1f4 | zero | 4096 | 2 | - |
| `pdata_padding` | 0x322c390 | 0xc70 | zero | 4096 | 2 | - |
| `rdata_padding` | 0x2e392b4 | 0x130 | zero | 4096 | 2 | - |
| `xdata_padding` | 0x3419eb8 | 0x148 | zero | 4096 | 2 | - |
| `bss_head` | 0x341aa40 | 0x5c0 | zero | 4096 | 4 | - |
| `bss_nv_state` | 0x341aa00 | 0x40 | zero | 4096 | 4 | - |
| `idata_padding` | 0x34202fc | 0xce8 | zero | 4096 | 2 | - |
| `tls_padding` | 0x3421010 | 0x1f0 | zero | 4096 | 8 | - |
| `rsrc_padding` | 0x3430580 | 0x80 | zero | 4096 | 2 | - |
| `reloc_padding` | 0x344aaee | 0x112 | zero | 4096 | 2 | - |
| `reloc_tail` | 0x344ac00 | 0x400 | zero | 4096 | 2 | - |
| `rdata_chat_notice` | 0x2ed5e78 | 0x140 | zero | 4096 | 2 | - |
| `rdata_god_stub` | 0x2e68755 | 0x1f3 | non-zero | 4096 | 2 | +0x0 `7f0000000000000000000000` at 17:37:19.077 |
