use std::ffi::OsStr;
use std::fs;
use std::io;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::fs::MetadataExt;
use std::ptr;

use uuid::Uuid;
use windows_sys::core::GUID;
use windows_sys::Win32::Foundation::S_OK;
use windows_sys::Win32::Storage::FileSystem::{GetDriveTypeW, FILE_ATTRIBUTE_REPARSE_POINT};
use windows_sys::Win32::System::Com::CoTaskMemFree;
use windows_sys::Win32::System::Environment::ExpandEnvironmentStringsW;
use windows_sys::Win32::UI::Shell::SHGetKnownFolderPath;

use crate::core::ports::{FileMeta, StatError, SysEnv};

const DRIVE_UNKNOWN: u32 = 0;
const DRIVE_NO_ROOT_DIR: u32 = 1;

pub(crate) fn to_wide_null(s: &str) -> Vec<u16> {
    OsStr::new(s).encode_wide().chain(Some(0)).collect()
}

fn map_io_err(err: io::Error) -> StatError {
    if err.kind() == io::ErrorKind::NotFound {
        StatError::NotFound {
            winerror: err.raw_os_error(),
        }
    } else {
        StatError::Other {
            message: err.to_string(),
        }
    }
}

fn meta_from_std(meta: &fs::Metadata) -> FileMeta {
    let attrs = meta.file_attributes();
    FileMeta {
        is_regular_file: meta.is_file(),
        is_reparse_point: (attrs & FILE_ATTRIBUTE_REPARSE_POINT) != 0,
    }
}

#[derive(Debug, Default, Clone, Copy)]
pub struct WinSysEnv;

impl SysEnv for WinSysEnv {
    fn expand_env(&self, raw: &str) -> String {
        if raw.is_empty() || !raw.contains('%') {
            return raw.to_string();
        }
        let src = to_wide_null(raw);
        unsafe {
            let needed = ExpandEnvironmentStringsW(src.as_ptr(), ptr::null_mut(), 0);
            if needed == 0 {
                return raw.to_string();
            }
            let mut buf = vec![0u16; needed as usize];
            let written = ExpandEnvironmentStringsW(src.as_ptr(), buf.as_mut_ptr(), needed);
            if written == 0 || written > needed {
                return raw.to_string();
            }
            let len = buf.iter().position(|&c| c == 0).unwrap_or(buf.len());
            String::from_utf16_lossy(&buf[..len])
        }
    }

    fn known_folder(&self, guid_text: &str) -> Option<String> {
        let parsed = Uuid::parse_str(guid_text).ok()?;
        let (d1, d2, d3, d4) = parsed.as_fields();
        let guid = GUID {
            data1: d1,
            data2: d2,
            data3: d3,
            data4: *d4,
        };
        let mut ptr_path: *mut u16 = ptr::null_mut();
        unsafe {
            let hr = SHGetKnownFolderPath(&guid, 0, ptr::null_mut(), &mut ptr_path);
            if hr != S_OK || ptr_path.is_null() {
                if !ptr_path.is_null() {
                    CoTaskMemFree(ptr_path as *const core::ffi::c_void);
                }
                return None;
            }
            let mut len = 0usize;
            while *ptr_path.add(len) != 0 {
                len += 1;
            }
            let slice = core::slice::from_raw_parts(ptr_path, len);
            let result = String::from_utf16_lossy(slice);
            CoTaskMemFree(ptr_path as *const core::ffi::c_void);
            Some(result)
        }
    }

    fn drive_ready(&self, root: &str) -> bool {
        if root.is_empty() {
            return false;
        }
        let wide = to_wide_null(root);
        let dtype = unsafe { GetDriveTypeW(wide.as_ptr()) };
        if dtype == DRIVE_UNKNOWN || dtype == DRIVE_NO_ROOT_DIR {
            return false;
        }
        fs::metadata(root).is_ok()
    }

    fn stat(&self, path: &str) -> Result<FileMeta, StatError> {
        fs::metadata(path).map(|m| meta_from_std(&m)).map_err(map_io_err)
    }

    fn lstat(&self, path: &str) -> Result<FileMeta, StatError> {
        fs::symlink_metadata(path)
            .map(|m| meta_from_std(&m))
            .map_err(map_io_err)
    }
}
