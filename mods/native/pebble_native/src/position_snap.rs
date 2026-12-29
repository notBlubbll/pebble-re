//! position-snap: a one-shot pose snap that any native mod can request from
//! any thread, performed by the client's own tick at the `/hub` snap site
//! (`slash_prefix.tick`, 2026-12-29).
//!
//! The server cannot move a 2301 client: a `teleported` frame drops its
//! connection, and it ignores the served save's location for the Hall (every
//! `.arena` sign-in of 2026-12-26..29 started at the Hub stand). What moves it
//! is the client's own `/hub` snap - the position, previous position and
//! velocity fields written on the tick (`slash_prefix`'s tick hook). This
//! module is the generic half of that: a request slot. A mod hands in a pose
//! with [`request`]; the tick site takes it with [`take`] and writes it where
//! the `/hub` snap writes, when its realm test allows. Nothing here knows a
//! realm or a client offset: the requester says whether the snap is for OUR
//! Hub only, and the tick site decides what OUR Hub is.
//!
//! Counter for a lab proof, read from outside the process:
//! `PEBBLE_POSITION_SNAP_REQUESTS` (requests made), `_DONE` (performed by the
//! tick), `_SKIPPED` (taken by the tick and not performed: the realm test
//! refused).

use core::ptr;
use core::sync::atomic::{AtomicU32, AtomicU64, Ordering};

/// `x`, `y`, `z`, `yaw`, `pitch`.
pub const FIELDS: usize = 5;

static TARGET: [AtomicU32; FIELDS] = [
    AtomicU32::new(0),
    AtomicU32::new(0),
    AtomicU32::new(0),
    AtomicU32::new(0),
    AtomicU32::new(0),
];
/// 0 = nothing pending; any other value = a request waits for the tick.
static PENDING: AtomicU32 = AtomicU32::new(0);
static HUB_ONLY: AtomicU32 = AtomicU32::new(0);

#[no_mangle]
pub static PEBBLE_POSITION_SNAP_REQUESTS: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_POSITION_SNAP_DONE: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_POSITION_SNAP_SKIPPED: AtomicU64 = AtomicU64::new(0);

/// A pose to snap to.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Pose {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub yaw: f32,
    pub pitch: f32,
}

impl Pose {
    /// The five `f32` as their bit patterns, in field order.
    pub const fn words(self) -> [u32; FIELDS] {
        [
            self.x.to_bits(),
            self.y.to_bits(),
            self.z.to_bits(),
            self.yaw.to_bits(),
            self.pitch.to_bits(),
        ]
    }

    /// The pose five `f32` bit patterns describe.
    pub const fn from_words(words: [u32; FIELDS]) -> Pose {
        Pose {
            x: f32::from_bits(words[0]),
            y: f32::from_bits(words[1]),
            z: f32::from_bits(words[2]),
            yaw: f32::from_bits(words[3]),
            pitch: f32::from_bits(words[4]),
        }
    }
}

/// Request a snap to `pose` on the client's next tick. With `hub_only` the
/// tick performs it in OUR Hub alone (a request that waits for the client to
/// get there is not served: see [`take`], which hands the request out once).
pub fn request(pose: Pose, hub_only: bool) {
    for (slot, word) in TARGET.iter().zip(pose.words()) {
        slot.store(word, Ordering::Relaxed);
    }
    HUB_ONLY.store(u32::from(hub_only), Ordering::Relaxed);
    PENDING.store(1, Ordering::Release);
    PEBBLE_POSITION_SNAP_REQUESTS.fetch_add(1, Ordering::Relaxed);
}

/// Whether a snap is pending.
pub fn pending() -> bool {
    PENDING.load(Ordering::Acquire) != 0
}

/// Take the pending request, if any: `(pose, hub_only)`. Taken once - a second
/// call answers `None` until the next [`request`].
pub fn take() -> Option<(Pose, bool)> {
    if PENDING.swap(0, Ordering::Acquire) == 0 {
        return None;
    }
    let mut words = [0u32; FIELDS];
    for (index, slot) in TARGET.iter().enumerate() {
        words[index] = slot.load(Ordering::Relaxed);
    }
    Some((Pose::from_words(words), HUB_ONLY.load(Ordering::Relaxed) != 0))
}

/// The tick performed the snap it took.
pub fn note_done() {
    PEBBLE_POSITION_SNAP_DONE.fetch_add(1, Ordering::Relaxed);
}

/// The tick took a request and its realm test refused it.
pub fn note_skipped() {
    PEBBLE_POSITION_SNAP_SKIPPED.fetch_add(1, Ordering::Relaxed);
}

// ------------------------------------------------------------------------- //
// Test seams
// ------------------------------------------------------------------------- //

/// Test seam of [`request`]: always 1.
#[no_mangle]
pub extern "C" fn pebble_test_position_snap_request(
    x: f32,
    y: f32,
    z: f32,
    yaw: f32,
    pitch: f32,
    hub_only: u32,
) -> u32 {
    request(Pose { x, y, z, yaw, pitch }, hub_only != 0);
    1
}

/// Test seam of [`take`]: 1 when a snap was pending - the five bit patterns
/// and the hub flag are then written to `out` (six `u32`; `out` may be null),
/// else 0.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_position_snap_take(out: *mut u32) -> u32 {
    match take() {
        None => 0,
        Some((pose, hub_only)) => {
            if !out.is_null() {
                for (index, word) in pose.words().iter().enumerate() {
                    ptr::write_unaligned(out.add(index), *word);
                }
                ptr::write_unaligned(out.add(FIELDS), u32::from(hub_only));
            }
            1
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Every test runs on the one static slot: start from none.
    fn drain() {
        while take().is_some() {}
    }

    #[test]
    fn a_request_is_pending_until_taken_once() {
        drain();
        assert!(!pending());
        let pose = Pose { x: 15.5, y: 65.0, z: 112.5, yaw: 1.5707964, pitch: 0.0 };
        request(pose, true);
        assert!(pending());
        assert_eq!(take(), Some((pose, true)));
        assert!(!pending());
        assert_eq!(take(), None);
    }

    #[test]
    fn the_pose_round_trips_through_its_bit_patterns() {
        let pose = Pose { x: -0.25, y: 1e-8, z: 3.5, yaw: -3.14159, pitch: 0.5 };
        assert_eq!(Pose::from_words(pose.words()), pose);
        drain();
        request(pose, false);
        assert_eq!(take(), Some((pose, false)));
    }

    #[test]
    fn a_new_request_replaces_the_one_waiting() {
        drain();
        request(Pose { x: 1.0, y: 2.0, z: 3.0, yaw: 4.0, pitch: 5.0 }, false);
        request(Pose { x: 9.0, y: 8.0, z: 7.0, yaw: 6.0, pitch: 5.0 }, true);
        assert_eq!(take(), Some((Pose { x: 9.0, y: 8.0, z: 7.0, yaw: 6.0, pitch: 5.0 }, true)));
        assert_eq!(take(), None);
    }

    #[test]
    fn the_seams_request_and_take() {
        drain();
        assert_eq!(unsafe { pebble_test_position_snap_take(ptr::null_mut()) }, 0);
        assert_eq!(pebble_test_position_snap_request(15.5, 65.0, 112.5, 0.25, 0.0, 1), 1);
        let mut out = [0u32; FIELDS + 1];
        assert_eq!(unsafe { pebble_test_position_snap_take(out.as_mut_ptr()) }, 1);
        assert_eq!(Pose::from_words([out[0], out[1], out[2], out[3], out[4]]),
                   Pose { x: 15.5, y: 65.0, z: 112.5, yaw: 0.25, pitch: 0.0 });
        assert_eq!(out[5], 1);
        assert_eq!(unsafe { pebble_test_position_snap_take(out.as_mut_ptr()) }, 0);
    }
}
