//! Build 2801, wgpu Vulkan and DX12. Follow the actual surface HWND and the present
//! mode chosen on each swapchain rebuild. No settings file or monitor polling.
mod display;

use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE};
use std::cell::Cell;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::{Duration, Instant};

#[no_mangle]
pub static PEBBLE_DISPLAY_PERIOD_NS: AtomicU64 = AtomicU64::new(0);
use PEBBLE_DISPLAY_PERIOD_NS as PERIOD_NS;
#[no_mangle]
pub static PEBBLE_DISPLAY_MODE: AtomicU64 = AtomicU64::new(u64::MAX);
#[no_mangle]
pub static PEBBLE_DISPLAY_PRESENTS: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_DISPLAY_WAITS: AtomicU64 = AtomicU64::new(0);

// VkPresentModeKHR: IMMEDIATE and MAILBOX are the two off modes. FIFO
// is mandatory on Vulkan; FIFO_RELAXED may tear after a missed refresh.
fn mode(request: u64) -> u64 {
    if request == 3 {
        2
    } else {
        request
    }
}

thread_local! {
    static DEADLINE: Cell<Option<(Instant, u64)>> = const { Cell::new(None) };
}

// Let FIFO absorb ordinary scheduling jitter. If presentation gets more
// than half a frame ahead, wait once. A slow frame resets the phase instead
// of accumulating credit for a burst. No spin or repeated clock checks.
fn schedule(now: Instant, previous: Option<(Instant, u64)>, ns: u64) -> (Instant, Duration) {
    let period = Duration::from_nanos(ns);
    let due = match previous {
        Some((t, old)) if old == ns && t > now => t,
        _ => now,
    };
    let lead = due - now;
    let wait = if lead > period / 2 {
        lead
    } else {
        Duration::ZERO
    };
    (due + period, wait)
}

#[no_mangle]
pub unsafe extern "C" fn pebble_display_window(ctx: &JmpContext, _: *mut u8) -> u32 {
    // VkWin32SurfaceCreateInfoKHR.hwnd, not the process's foreground window.
    display::attach(ctx.rbx as usize);
    ACTION_CONTINUE
}

#[no_mangle]
pub extern "C" fn pebble_display_configure(ctx: &mut JmpContext, _: *mut u8) -> u32 {
    ctx.r10 = mode(ctx.r10);
    PEBBLE_DISPLAY_MODE.store(ctx.r10, Relaxed);
    ACTION_CONTINUE
}

#[no_mangle]
pub extern "C" fn pebble_display_present(_: &JmpContext, _: *mut u8) -> u32 {
    pace(PEBBLE_DISPLAY_MODE.load(Relaxed) == 2)
}

#[no_mangle]
pub unsafe extern "C" fn pebble_dx12_window(ctx: &JmpContext, _: *mut u8) -> u32 {
    // Win32 handle, before wgpu chooses HWND or DirectComposition.
    display::attach(ctx.rdi as usize);
    ACTION_CONTINUE
}

#[no_mangle]
pub extern "C" fn pebble_dx12_present(ctx: &mut JmpContext, _: *mut u8) -> u32 {
    // IDXGISwapChain::Present(SyncInterval, Flags). Interval zero covers
    // both mailbox and immediate; preserve the game's tearing choice there.
    let synced = ctx.rdx as u32 != 0;
    if synced {
        ctx.rdx = 1;
        ctx.r8 &= !0x200; // DXGI_PRESENT_ALLOW_TEARING requires interval zero
    }
    // Keep DXGI intervals distinct from Vulkan's VkPresentModeKHR values.
    PEBBLE_DISPLAY_MODE.store(0x100 | u64::from(synced), Relaxed);
    pace(synced)
}

fn pace(synced: bool) -> u32 {
    PEBBLE_DISPLAY_PRESENTS.fetch_add(1, Relaxed);
    let ns = PERIOD_NS.load(Relaxed);
    DEADLINE.with(|clock| {
        if ns == 0 || !synced {
            clock.set(None);
            return;
        }
        let (next, wait) = schedule(Instant::now(), clock.get(), ns);
        clock.set(Some((next, ns)));
        if !wait.is_zero() {
            PEBBLE_DISPLAY_WAITS.fetch_add(1, Relaxed);
            std::thread::sleep(wait);
        }
    });
    ACTION_CONTINUE
}

macro_rules! site {
    ($tramp:ident, $handler:ident, $original:ident, $skip:ident, $export:ident) => {
        #[no_mangle]
        pub static $original: AtomicU64 = AtomicU64::new(0);
        #[no_mangle]
        pub static $skip: AtomicU64 = AtomicU64::new(0);
        extern "C" {
            fn $tramp();
        }
        #[no_mangle]
        pub static $export: unsafe extern "C" fn() = $tramp;
        crate::pebble_jmp_trampoline!($tramp, $handler, $original, $skip);
    };
}
site!(
    tramp_display_window,
    pebble_display_window,
    DISPLAY_WINDOW_ORIGINAL,
    DISPLAY_WINDOW_SKIP,
    DISPLAY_WINDOW_TRAMP
);
site!(
    tramp_display_configure,
    pebble_display_configure,
    DISPLAY_CONFIG_ORIGINAL,
    DISPLAY_CONFIG_SKIP,
    DISPLAY_CONFIG_TRAMP
);
site!(
    tramp_display_present,
    pebble_display_present,
    DISPLAY_PRESENT_ORIGINAL,
    DISPLAY_PRESENT_SKIP,
    DISPLAY_PRESENT_TRAMP
);
site!(
    tramp_dx12_window,
    pebble_dx12_window,
    DX12_WINDOW_ORIGINAL,
    DX12_WINDOW_SKIP,
    DX12_WINDOW_TRAMP
);
site!(
    tramp_dx12_present,
    pebble_dx12_present,
    DX12_PRESENT_ORIGINAL,
    DX12_PRESENT_SKIP,
    DX12_PRESENT_TRAMP
);

pub fn registry() -> Vec<Hook> {
    fn hook(id: &'static str, va: usize, bytes: &'static [u8], export: &'static str) -> Hook {
        let resume = va + bytes.len();
        Hook {
            id,
            mod_name: "desktop_sync",
            hook_va: va,
            original: bytes,
            entry: Entry::Jmp {
                resume,
                skip: resume,
            },
            trampoline_export: export,
            exclude_patches: &[],
        }
    }
    vec![
        hook(
            "desktop_sync.window",
            0x1424fb23c,
            &[0x48, 0x89, 0x5c, 0x24, 0x50],
            "DISPLAY_WINDOW_TRAMP",
        ),
        hook(
            "desktop_sync.configure",
            0x142585896,
            &[0x44, 0x89, 0x94, 0x24, 0x70, 2, 0, 0],
            "DISPLAY_CONFIG_TRAMP",
        ),
        hook(
            "desktop_sync.present",
            0x142587fba,
            &[0x48, 0x8d, 0x94, 0x24, 8, 1, 0, 0],
            "DISPLAY_PRESENT_TRAMP",
        ),
        hook(
            "desktop_sync.dx12.window",
            0x1425284ed,
            &[0x80, 0xba, 0x91, 0, 0, 0, 0],
            "DX12_WINDOW_TRAMP",
        ),
        hook(
            "desktop_sync.dx12.present",
            0x14252ebcb,
            &[0x49, 0x81, 0xc6, 0xd8, 0, 0, 0],
            "DX12_PRESENT_TRAMP",
        ),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn dxgi_preserves_off_and_enforces_one_refresh_on() {
        let mut ctx: JmpContext = unsafe { std::mem::zeroed() };
        for (interval, flags, expected) in [
            (0, 0, (0, 0)),
            (0, 0x200, (0, 0x200)),
            (1, 0, (1, 0)),
            (2, 0x208, (1, 8)),
        ] {
            ctx.rdx = interval;
            ctx.r8 = flags;
            assert_eq!(pebble_dx12_present(&mut ctx, std::ptr::null_mut()), ACTION_CONTINUE);
            assert_eq!((ctx.rdx, ctx.r8), expected);
        }
    }
    #[test]
    fn rates_and_modes() {
        assert_eq!(display::period(60000, 1001), Some(16_683_333));
        assert_eq!(display::period(144, 1), Some(6_944_444));
        assert_eq!(display::period(60, 0), None);
        assert_eq!(display::period(0, 1), None);
        assert_eq!([0, 1, 2, 3, 77].map(mode), [0, 1, 2, 2, 77]);
    }
    #[test]
    fn pace_without_double_wait() {
        let t = Instant::now();
        let ns = 10_000_000;
        let ms = Duration::from_millis;
        let (next, wait) = schedule(t, None, ns);
        assert!(wait.is_zero());
        let last = Some((next, ns));
        assert_eq!(schedule(t + ms(2), last, ns).1, ms(8));
        assert!(schedule(t + ms(9), last, ns).1.is_zero());
        assert!(schedule(t + ms(2), last, ns / 2).1.is_zero());
        assert_eq!(
            schedule(t + ms(250), last, ns),
            (t + ms(260), Duration::ZERO)
        );
    }
}
