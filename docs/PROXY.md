# Experimental proxy ground-item view filter

The independent-server experiment and the official-server proxy are separate.
The proxy has an **opt-in, client-view-only** filter for noisy incoming ground
item announcements. It has synthetic tests, but has **not** been validated with
an actual game client. Use only with a disposable profile and no valuable items;
partial client/server ground state can have unverified effects on inventory and
saves. A copied local profile does not isolate an official online account/world.

For a future proxy launch, opt in in the proxy's own PowerShell environment:

```powershell
$env:PEBBLE_PROXY_GROUND_VIEW_FILTER = '1'
python _re/proxy.py
```

The setting is off by default and ignored when `PEBBLE_PROXY_TRANSPARENT=1`.
Existing proxy processes do not reload code or environment changes; enabling it
requires a separate future launch, not a modification of the running client.

The filter forwards at most one **newly visible** ground item per five seconds
per connection and suppresses other new items at exactly the same coordinates
as a currently visible item in the same realm. It filters `ground_news` and
`ground_items` pages, preserving pagination cursors. Suppressed IDs remain hidden
until the server sends their removal, or the proxy connection ends. It does not
queue suppressed items for later display. Valid updates to an already visible ID
pass through; if two visible items later move together, the filter does not
fabricate a removal. It also cannot hide items the client independently created
before an announcement.

This is not an authoritative despawn or a drop-rate limit: server items remain
unchanged and may reappear on reconnect. Client-to-server drop, pickup and
`lost` requests, acknowledgements and server `gone` notices are forwarded
unchanged. The original private capture still contains unfiltered traffic. A
tracking limit disables filtering and forwards subsequent frames unchanged;
malformed or unknown messages also pass unchanged. Do not assume filtering
prevents outgoing spam, duplicates, inventory loss, or server-side clutter.

Run the synthetic unit and proxy-pump tests with:

```powershell
python -m unittest _re.test_ground_display_filter
```
