//! god-mode chat half: `.godmode`/`.god` toggle and `.heal`, ported from the
//! chat section of the assembly stub `god_mode_1207.STUB`
//! (`mods/clientside/src/god_mode_1207.py`).
//!
//! The Python mod hooks the connected plain-chat path at `0x14003FB6D`
//! (`test rdi,rdi; je 0x14003FB7C`, 5 bytes) and jumps into the stub.  The
//! stub
//!
//! * with an empty line (`rdi == 0`) jumps to `0x14003FB7C` (the call site),
//! * with a line that is not `.`/`/`-prefixed jumps to `0x14003FB72` (the
//!   next hook in the chain),
//! * toggles the one-byte god flag on `.godmode`/`.god` and prints
//!   `God mode enabled.`/`God mode disabled.`,
//! * calls the client's max-health routine, stores the result in
//!   `client+0x145A4` and prints `Healed.` on `.heal`,
//! * and jumps to the chat epilogue after either command.
//!
//! This completes the mod whose damage half is `god_mode.damage`
//! (`src/mods/god_mode.rs`, the pilot).  The flag lives at the same address
//! the pilot reads (`0x142B8EAAB`, the Python stub's tail), so both hooks see
//! one flag; the pilot's doc records that the chat side owns it.
//!
//! The hook site is **mid-function**: the handler selects its continuation
//! (call site, next hook, or epilogue) instead of returning to one resume
//! address, and it reads the client from `[rsp+0x70]` at the hook site.
//! Only the decision logic and its differential seam are ported until the
//! mid-function entry kind is available; the Python stub stays enabled.

pub const MOD_NAME: &str = "god-mode";
pub const HOOK_ID: &str = "god_mode.chat";

/// `test rdi,rdi; je 0x14003FB7C` - the five bytes the Python hook displaces.
pub const HOOK_VA: usize = 0x14003FB6D;
pub const ORIGINAL: &[u8] = &[0x48, 0x85, 0xFF, 0x74, 0x0A];
/// The `je` target for an empty line (the dispatcher call site).
pub const EMPTY_TARGET_VA: usize = 0x14003FB7C;
/// Where the non-empty, non-command path continues (the next hook).
pub const RESUME_VA: usize = 0x14003FB72;
/// Chat epilogue the command paths jump to.
pub const EPILOGUE_VA: usize = 0x140046DB7;

/// Max-health routine: `(client) -> i32`.
pub const MAX_HEALTH_VA: usize = 0x1400CF400;
/// Local chat printer: `(client, text, len)`.
pub const PRINTER_VA: usize = 0x1402C37B0;
/// Current/max health field `.heal` writes.
pub const HEALTH_OFFSET: usize = 0x145A4;
/// The client pointer lives at `[rsp+0x70]` at the hook site.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

/// The god flag byte (shared with `god_mode.damage`).
pub const FLAG_VA: usize = 0x142B8EAAB;

pub const MSG_ON: &[u8] = b"\xc2\xa7aGod mode enabled.";
pub const MSG_OFF: &[u8] = b"\xc2\xa7cGod mode disabled.";
pub const MSG_HEAL: &[u8] = b"\xc2\xa7aHealed.";

/// What the stub does with one chat line.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Empty line: jump to the dispatcher call site.
    Empty,
    /// Ordinary chat: continue at the next hook.
    Pass,
    /// `.godmode`/`.god`: flip the flag, print the new state, epilogue.
    Toggle,
    /// `.heal`: set health to max, print, epilogue.
    Heal,
}

/// Parse one chat line exactly like the stub.
///
/// Commands are case-insensitive through `| 0x20` on every compared byte, may
/// be followed by spaces, tabs or more words, and must match exactly (a
/// longer word such as `.godmodex` is not a command).
pub fn decide(line: &[u8]) -> Decision {
    if line.is_empty() {
        return Decision::Empty;
    }
    if line[0] != b'.' && line[0] != b'/' {
        return Decision::Pass;
    }
    let len = line.len();
    // `.godmode`: len >= 8, [1..5] == "godm", [4..8] == "mode".
    if len >= 8
        && fold_eq(&line[1..5], b"godm")
        && fold_eq(&line[4..8], b"mode")
        && (len == 8 || line[8] == b' ' || line[8] == b'\t')
    {
        return Decision::Toggle;
    }
    // `.god`: len >= 4, [1..3] == "go", [3] == 'd'.
    if len >= 4
        && fold_eq(&line[1..3], b"go")
        && line[3] | 0x20 == b'd'
        && (len == 4 || line[4] == b' ' || line[4] == b'\t')
    {
        return Decision::Toggle;
    }
    // `.heal`: len >= 5, [1..5] == "heal".
    if len >= 5
        && fold_eq(&line[1..5], b"heal")
        && (len == 5 || line[5] == b' ' || line[5] == b'\t')
    {
        return Decision::Heal;
    }
    Decision::Pass
}

/// `or 0x20` on every byte, the stub's case fold, compared to `want`.
fn fold_eq(bytes: &[u8], want: &[u8]) -> bool {
    bytes.len() == want.len()
        && bytes.iter().zip(want).all(|(&byte, &expected)| byte | 0x20 == expected)
}

/// The flag value after a toggle.
pub fn toggled(flag: u8) -> u8 {
    flag ^ 1
}

/// The game calls the chat half makes, behind one boundary: the handler runs
/// them for real, the differential seam records them.
pub trait Effects {
    /// The client's max-health routine.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn max_health(&mut self, client: *mut u8) -> i32;
    /// The local chat printer.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]);
}

/// The continuation the stub takes after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Empty line: jump to the dispatcher call site.
    Empty,
    /// Ordinary chat: continue at the next hook.
    Pass,
    /// A command ran: jump to the chat epilogue.
    Consumed,
}

/// The stub's effectful half: parse, then run the command through `effects`.
///
/// # Safety
/// `client` must point to the mapped client struct, `flag` to the god flag
/// byte and `effects` must accept the client pointer.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], flag: *mut u8,
                                effects: &mut E) -> Action {
    match decide(line) {
        Decision::Empty => Action::Empty,
        Decision::Pass => Action::Pass,
        Decision::Toggle => {
            let new = toggled(*flag);
            *flag = new;
            effects.print(client, if new != 0 { MSG_ON } else { MSG_OFF });
            Action::Consumed
        }
        Decision::Heal => {
            let max = effects.max_health(client);
            core::ptr::write_unaligned(
                (client as usize + HEALTH_OFFSET) as *mut i32, max);
            effects.print(client, MSG_HEAL);
            Action::Consumed
        }
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/god_mode_chat.py`.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct Outcome {
    /// 0 = empty line, 1 = pass, 2 = toggle (flag on), 3 = toggle (flag off),
    /// 4 = heal.
    pub path: u32,
    /// Flag byte after the run.
    pub flag: u8,
    /// Health field after the run.
    pub health: i32,
    /// Client passed to the max-health routine (0 when not called).
    pub max_health_client: u64,
    /// Printed message index: 0 none, 1 on, 2 off, 3 heal.
    pub print: u32,
    /// Client and length passed to the printer.
    pub print_client: u64,
    pub print_len: u64,
}

/// Differential seam for `_re/native_checks/god_mode_chat.py`: the same
/// decision and effects as the handler, with the game functions replaced by
/// recorded values.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct, `flag` to one writable byte and `out` to a writable [`Outcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_god_mode_chat(
    line: *const u8,
    len: usize,
    client: *const u8,
    flag: *mut u8,
    max_health: i32,
    out: *mut Outcome,
) -> u32 {
    if out.is_null() || flag.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = Outcome::default();
    if line.is_null() || client.is_null() {
        out.flag = *flag;
        return 0;
    }
    let text = core::slice::from_raw_parts(line, len);
    let client = client as usize;
    let health_ptr = (client + HEALTH_OFFSET) as *mut i32;
    {
        let mut recorder = Recorder { out, max_health };
        match apply(client as *mut u8, text, flag, &mut recorder) {
            Action::Empty => out.path = 0,
            Action::Pass => out.path = 1,
            Action::Consumed => {
                out.path = if out.print == 3 {
                    4
                } else if out.print == 1 {
                    2
                } else {
                    3
                };
            }
        }
    }
    out.flag = *flag;
    out.health = health_ptr.read_unaligned();
    out.path
}

/// [`Effects`] that records every call into an [`Outcome`].
struct Recorder<'a> {
    out: &'a mut Outcome,
    max_health: i32,
}

impl Effects for Recorder<'_> {
    unsafe fn max_health(&mut self, client: *mut u8) -> i32 {
        self.out.max_health_client = client as u64;
        self.max_health
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        self.out.print = if text == MSG_ON {
            1
        } else if text == MSG_OFF {
            2
        } else {
            3
        };
        self.out.print_client = client as u64;
        self.out.print_len = text.len() as u64;
    }
}

/// Unused until the mid-function entry lands; keeps the module linked into
/// the DLL (and its constants documented) without registering a hook.
pub fn registry() -> Vec<crate::Hook> {
    Vec::new()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn godmode_and_god_match_with_trailing_words() {
        for line in [&b".godmode"[..], b"/godmode", b"/GODMODE", b".GODMODE",
                     b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   ",
                     b"./god"] {
            if line == b"./god" {
                continue; // line[1] is '/', not a command prefix
            }
            assert_eq!(decide(line), Decision::Toggle, "{line:?}");
        }
    }

    #[test]
    fn godmode_is_checked_before_god() {
        // `.godmode` must not be taken as `.god` + trailing 'm'.
        assert_eq!(decide(b".godmode"), Decision::Toggle);
        assert_eq!(decide(b".godmodex"), Decision::Pass);
        assert_eq!(decide(b".godmod"), Decision::Pass);
    }

    #[test]
    fn heal_matches_with_trailing_words() {
        for line in [&b".heal"[..], b"/heal", b".HEAL", b".heal now"] {
            assert_eq!(decide(line), Decision::Heal, "{line:?}");
        }
        assert_eq!(decide(b".healx"), Decision::Pass);
    }

    #[test]
    fn other_chat_passes_and_empty_lines_are_distinct() {
        for line in [&b"hello"[..], b".godfoo", b".tp 1 2 3", b"x", b".", b"/"] {
            assert_eq!(decide(line), Decision::Pass, "{line:?}");
        }
        assert_eq!(decide(b""), Decision::Empty);
    }

    #[test]
    fn toggle_flips_the_low_bit() {
        assert_eq!(toggled(0), 1);
        assert_eq!(toggled(1), 0);
        assert_eq!(toggled(0xFE), 0xFF);
    }

    #[test]
    fn seam_heals() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".heal";
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 4);
        assert_eq!(out.max_health_client, client.as_ptr() as u64);
        assert_eq!(out.health, 28);
        assert_eq!(out.print, 3);
        assert_eq!(out.print_len, MSG_HEAL.len() as u64);
        assert_eq!(out.flag, 0);
    }

    #[test]
    fn seam_toggles_the_flag() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".god";
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 2);
        assert_eq!(out.flag, 1);
        assert_eq!(out.print, 1);
        assert_eq!(out.print_len, MSG_ON.len() as u64);
        assert_eq!(out.max_health_client, 0);
        // Second run toggles back off.
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 3);
        assert_eq!(out.flag, 0);
        assert_eq!(out.print, 2);
        assert_eq!(out.print_len, MSG_OFF.len() as u64);
    }

    #[test]
    fn seam_records_pass_and_empty() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let path = unsafe {
            pebble_test_god_mode_chat(b"hello".as_ptr(), 5, client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.print, 0);
        let path = unsafe {
            pebble_test_god_mode_chat(b"".as_ptr(), 0, client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(out.print, 0);
    }

    #[test]
    fn seam_fails_closed_on_null_pointers() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(core::ptr::null(), 0, client.as_mut_ptr(),
                                      &mut flag, 0, &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(b".god".as_ptr(), 4, core::ptr::null(),
                                      &mut flag, 0, &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(b".god".as_ptr(), 4, client.as_mut_ptr(),
                                      core::ptr::null_mut(), 0, &mut out)
        }, 0);
    }

    #[test]
    fn documented_addresses_are_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x3FB6D);
        assert_eq!(rva(EMPTY_TARGET_VA), 0x3FB7C);
        assert_eq!(rva(RESUME_VA), 0x3FB72);
        assert_eq!(rva(EPILOGUE_VA), 0x46DB7);
        assert_eq!(rva(MAX_HEALTH_VA), 0xCF400);
        assert_eq!(rva(PRINTER_VA), 0x2C37B0);
        // The flag is the Python stub's tail byte and the pilot's FLAG_VA.
        assert_eq!(FLAG_VA, crate::mods::god_mode::FLAG_VA);
    }
}
