# Chat-channel capture comparison (sanitized)

All captures are private; this report contains no account IDs, names, message bodies, tokens, or appearance values. Counts were extracted read-only from `_re/captures/` and `_re/local-profile/` logs. These proxy logs merge connections, so timing and echo correlations do not identify individual recipients.

## Transparent official build 1207

- `_re/captures/session-20261213-110424.log` starts with `transparent=True`; the two recorded `hello` frames advertise build `2026121207`, protocol 4.
- One `C>S channel_chat` was observed for each scope: Global (`global:true`, no `friends`); World (`global:false`, no `friends`); Friends (`global:false,friends:true`). All contained `look`.
- For each of these three sends, a `S>C styled_chat` with matching text was found within five seconds; that response retained the same global/friends flags and the same look. This is an approximate echo correlation; shared text and the combined-connection log mean it does not by itself prove the set of recipients.
- All 15 `styled_chat` frames in that capture had `look`; none had `style`. This is a sample, not a protocol requirement. In separate transparent capture `session-20261213-152241.jsonl`, prior inspection found all 436 parsed `styled_chat` frames had integer looks.
- Eight incoming `styled_chat` messages appeared before the first recorded `channel_chat` in the 110424 combined log. Many other server message types preceded that send as well, and the logs mix connections. Therefore this correlation cannot establish which message enables channel support.

## Modified official build 1205 session

- `session-20261213-161341.log` has `transparent=False`, and since 17:16:25 contains the spoofed 1205 client's welcome. The build-number shim and creative/editable injections mean this is not a transparent reference recording.
- At inspection, there were 101 outgoing global `channel_chat` frames, each with `look`; no outgoing World, Friends, plain `chat`, or `direct_chat` was seen. Matching text echoes within five seconds retained `global`/friends flags and look for 95 of those 101; the other six are not proof of failure. Later traffic can change these totals.
- Incoming `styled_chat` included examples both with and without `style`; every one in the sampled session had `look`.
- Independent safety observation: the official server returned two `progress_saved`, followed by at least 338 `progress_rejected` and 53 `blocks_rejected` responses in the modified 1205 session through 18:10. The user was warned; causation between build spoofing, creative injection, and other validation is unproven.

## Local server comparison

- Earlier single-client `_re/local-profile/secure-signin-20261213-120753-258/server-captures/server-20261213-120755-060954.log`: the first observed client chat was untagged `chat`; afterward the server echoed `styled_chat` with `global` and `style` but no `look`, and further outgoing client messages remained untagged.
- Two later multi-client test-server recordings show a local server `styled_chat` without `look` before the first untagged outgoing `chat`. Local log entries are truncated at 300 characters and multiple connections share the log.
- Difference: these observed local `styled_chat` frames lacked `look`, while the official frames above had it. This is a testable hypothesis, **not proof** of the PBCHST v4 producer or of a causal relationship; many other initial server messages differ. An isolated experiment should use only the test player's own genuinely reported look, not a real player's appearance from captures or an invented account look, and compare output before and after one controlled change.
- Existing `_re/server.py` explicitly routes tagged global/friends/world traffic; untagged ordinary chat defaults to rejection to avoid leaking private intent. `PEBBLE_UNTAGGED_CHAT=global` is an opt-in privacy-risk fallback, not channel support.

## Remaining gaps

- The network trigger that sets client latch `app+0x6215`/PBCHST v4 is not established.
- No direct-message exchange is captured. Do not infer its response schema from the outgoing serializer alone.
- The official recipient sets (different realms, accepted friends versus non-friends) need controlled multi-client tests; echoes alone do not demonstrate routing confidentiality.
- Client portrait renderer and the effect of head-look publications remain unverified.
