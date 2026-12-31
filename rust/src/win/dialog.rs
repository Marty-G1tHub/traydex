use std::ptr;

use windows_sys::Win32::UI::WindowsAndMessaging::{
    MessageBoxW, IDYES, MB_ICONERROR, MB_ICONQUESTION, MB_OK, MB_YESNO,
};

use super::fs::to_wide_null;

pub fn confirm_yes_no(title: &str, message: &str) -> bool {
    let w_title = to_wide_null(title);
    let w_msg = to_wide_null(message);
    let res = unsafe {
        MessageBoxW(
            ptr::null_mut(),
            w_msg.as_ptr(),
            w_title.as_ptr(),
            MB_YESNO | MB_ICONQUESTION,
        )
    };
    res == IDYES
}

pub fn show_error(title: &str, message: &str) {
    let w_title = to_wide_null(title);
    let w_msg = to_wide_null(message);
    unsafe {
        MessageBoxW(
            ptr::null_mut(),
            w_msg.as_ptr(),
            w_title.as_ptr(),
            MB_OK | MB_ICONERROR,
        );
    }
}
