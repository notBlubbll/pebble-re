//! Win32 display notifications. The render path never enumerates displays.
use super::PERIOD_NS;
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed};

static MONITOR: AtomicUsize = AtomicUsize::new(0);
static WINDOW: AtomicUsize = AtomicUsize::new(0);
#[no_mangle]
pub static PEBBLE_DISPLAY_QUERIES: AtomicU64 = AtomicU64::new(0);

// Windows x64, QDC_ONLY_ACTIVE_PATHS. Keep the opaque portions of the
// DISPLAYCONFIG structures at their SDK offsets; no external dependencies.
#[repr(C)]
#[derive(Default, Clone, Copy)]
struct Path {
    source: [u32; 3], // adapter LUID, source id
    fields: [u32; 9],
    numerator: u32,
    denominator: u32,
    tail: [u32; 4],
}
#[repr(C)]
struct SourceName {
    kind: u32,
    size: u32,
    source: [u32; 3],
    name: [u16; 32],
}
#[repr(C)]
struct MonitorInfo {
    size: u32,
    rects_and_flags: [i32; 9],
    name: [u16; 32],
}
const _: () = assert!(
    size_of::<Path>() == 72 && size_of::<SourceName>() == 84 && size_of::<MonitorInfo>() == 104
);

#[link(name = "user32")]
extern "system" {
    fn MonitorFromWindow(window: usize, flags: u32) -> usize;
    fn GetMonitorInfoW(monitor: usize, info: *mut MonitorInfo) -> i32;
    fn GetDisplayConfigBufferSizes(flags: u32, paths: *mut u32, modes: *mut u32) -> i32;
    fn QueryDisplayConfig(
        flags: u32,
        np: *mut u32,
        paths: *mut Path,
        nm: *mut u32,
        modes: *mut [u64; 8],
        topology: *mut u32,
    ) -> i32;
    fn DisplayConfigGetDeviceInfo(info: *mut SourceName) -> i32;
}
type Callback = unsafe extern "system" fn(usize, u32, usize, isize, usize, usize) -> isize;
#[link(name = "comctl32")]
extern "system" {
    fn SetWindowSubclass(window: usize, cb: Callback, id: usize, data: usize) -> i32;
    fn RemoveWindowSubclass(window: usize, cb: Callback, id: usize) -> i32;
    fn DefSubclassProc(window: usize, msg: u32, w: usize, l: isize) -> isize;
}

pub(super) fn period(n: u32, d: u32) -> Option<u64> {
    if n == 0 || d == 0 {
        return None;
    }
    let ns = (1_000_000_000 * u64::from(d) + u64::from(n) / 2) / u64::from(n);
    (500_000..=100_000_000).contains(&ns).then_some(ns)
}

unsafe fn query(monitor: usize) -> Option<u64> {
    PEBBLE_DISPLAY_QUERIES.fetch_add(1, Relaxed);
    let mut info: MonitorInfo = std::mem::zeroed();
    info.size = size_of::<MonitorInfo>() as u32;
    if GetMonitorInfoW(monitor, &mut info) == 0 {
        return None;
    }
    let (mut np, mut nm) = (0, 0);
    if GetDisplayConfigBufferSizes(2, &mut np, &mut nm) != 0
        || np == 0
        || np > 1024
        || nm == 0
        || nm > 4096
    {
        return None;
    }
    let mut paths = vec![Path::default(); np as usize];
    let mut modes = vec![[0u64; 8]; nm as usize];
    if QueryDisplayConfig(
        2,
        &mut np,
        paths.as_mut_ptr(),
        &mut nm,
        modes.as_mut_ptr(),
        std::ptr::null_mut(),
    ) != 0
    {
        return None;
    }
    paths
        .iter()
        .take(np as usize)
        .filter_map(|path| {
            let mut source = SourceName {
                kind: 1,
                size: size_of::<SourceName>() as u32,
                source: path.source,
                name: [0; 32],
            };
            if DisplayConfigGetDeviceInfo(&mut source) != 0
                || source.name.split(|&v| v == 0).next() != info.name.split(|&v| v == 0).next()
            {
                return None;
            }
            period(path.numerator, path.denominator)
        })
        .max() // cloned screens: stay within the slower display's rate
}

unsafe fn refresh(window: usize, force: bool) {
    let monitor = MonitorFromWindow(window, 2); // MONITOR_DEFAULTTONEAREST
    if MONITOR.swap(monitor, Relaxed) != monitor || force {
        PERIOD_NS.store(query(monitor).unwrap_or(0), Relaxed);
    }
}

unsafe extern "system" fn notify(
    hwnd: usize,
    msg: u32,
    w: usize,
    l: isize,
    id: usize,
    _: usize,
) -> isize {
    if msg == 0x82 {
        // WM_NCDESTROY
        RemoveWindowSubclass(hwnd, notify, id);
        if WINDOW.compare_exchange(hwnd, 0, Relaxed, Relaxed).is_ok() {
            PERIOD_NS.store(0, Relaxed);
            MONITOR.store(0, Relaxed);
        }
    } else if WINDOW.load(Relaxed) == hwnd {
        match msg {
            0x47 => refresh(hwnd, false),        // WM_WINDOWPOSCHANGED
            0x7e | 0x2e0 => refresh(hwnd, true), // display mode / DPI changed
            _ => {}
        }
    }
    DefSubclassProc(hwnd, msg, w, l)
}

pub(super) unsafe fn attach(hwnd: usize) {
    if hwnd == 0 || WINDOW.load(Relaxed) == hwnd {
        return;
    }
    // A cross-thread subclass fails. Leave pacing entirely to Vulkan then,
    // so a move to a faster screen cannot leave a stale software limit.
    if SetWindowSubclass(hwnd, notify, 1, 0) != 0 {
        WINDOW.store(hwnd, Relaxed);
        refresh(hwnd, true);
    }
}
