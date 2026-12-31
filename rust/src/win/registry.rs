use std::ptr;

use windows_sys::Win32::Foundation::{ERROR_FILE_NOT_FOUND, ERROR_NO_MORE_ITEMS, ERROR_SUCCESS};
use windows_sys::Win32::System::Registry::{
    RegCloseKey, RegDeleteKeyW, RegEnumKeyExW, RegOpenKeyExW, RegQueryValueExW, HKEY,
    HKEY_CURRENT_USER, KEY_READ, KEY_WRITE, REG_BINARY, REG_DWORD, REG_EXPAND_SZ, REG_SZ,
};

use crate::core::model::{RawEntry, RegValue};
use crate::core::ops::safe_key;
use crate::core::ports::{RegistryStore, TrayError};
use crate::core::REGISTRY_ROOT;

use super::fs::to_wide_null;

struct RegKeyGuard(HKEY);

impl Drop for RegKeyGuard {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe {
                RegCloseKey(self.0);
            }
        }
    }
}

fn open_hkcu(subkey: &str, access: u32) -> Result<RegKeyGuard, u32> {
    let wide = to_wide_null(subkey);
    let mut handle: HKEY = ptr::null_mut();
    let status = unsafe { RegOpenKeyExW(HKEY_CURRENT_USER, wide.as_ptr(), 0, access, &mut handle) };
    if status == ERROR_SUCCESS {
        Ok(RegKeyGuard(handle))
    } else {
        Err(status)
    }
}

fn enum_subkeys(handle: HKEY) -> Vec<String> {
    let mut names = Vec::new();
    let mut index = 0u32;
    let mut buf = vec![0u16; 512];
    loop {
        let mut len = buf.len() as u32;
        let status = unsafe {
            RegEnumKeyExW(
                handle,
                index,
                buf.as_mut_ptr(),
                &mut len,
                ptr::null(),
                ptr::null_mut(),
                ptr::null_mut(),
                ptr::null_mut(),
            )
        };
        if status == ERROR_NO_MORE_ITEMS {
            break;
        }
        if status == ERROR_SUCCESS {
            names.push(String::from_utf16_lossy(&buf[..len as usize]));
        }
        index += 1;
    }
    names
}

fn query_value(handle: HKEY, name: &str) -> Option<RegValue> {
    let wide_name = to_wide_null(name);
    let mut kind = 0u32;
    let mut size = 0u32;
    let status = unsafe {
        RegQueryValueExW(
            handle,
            wide_name.as_ptr(),
            ptr::null(),
            &mut kind,
            ptr::null_mut(),
            &mut size,
        )
    };
    if status != ERROR_SUCCESS {
        return None;
    }
    let mut data = vec![0u8; size as usize];
    let mut size2 = size;
    let status2 = unsafe {
        RegQueryValueExW(
            handle,
            wide_name.as_ptr(),
            ptr::null(),
            &mut kind,
            data.as_mut_ptr(),
            &mut size2,
        )
    };
    if status2 != ERROR_SUCCESS {
        return None;
    }
    data.truncate(size2 as usize);

    match kind {
        REG_SZ => Some(RegValue::Sz(decode_utf16_bytes(&data))),
        REG_EXPAND_SZ => Some(RegValue::ExpandSz(decode_utf16_bytes(&data))),
        REG_DWORD if data.len() >= 4 => {
            let v = u32::from_le_bytes([data[0], data[1], data[2], data[3]]);
            Some(RegValue::Dword(v))
        }
        REG_BINARY => Some(RegValue::Binary(data)),
        _ => Some(RegValue::Other),
    }
}

fn decode_utf16_bytes(bytes: &[u8]) -> String {
    let mut u16s = Vec::with_capacity(bytes.len() / 2);
    for chunk in bytes.chunks_exact(2) {
        u16s.push(u16::from_le_bytes([chunk[0], chunk[1]]));
    }
    while u16s.last() == Some(&0) {
        u16s.pop();
    }
    String::from_utf16_lossy(&u16s)
}

fn delete_tree_hkcu(full_path: &str) -> Result<(), TrayError> {
    let children = match open_hkcu(full_path, KEY_READ) {
        Ok(guard) => enum_subkeys(guard.0),
        Err(code) if code == ERROR_FILE_NOT_FOUND => return Ok(()),
        Err(code) => {
            return Err(TrayError::Io(format!(
                "打开注册表键失败 ({full_path}): WinError {code}"
            )))
        }
    };

    for child in children {
        if !safe_key(&child) {
            return Err(TrayError::UnsafeSubkey(child));
        }
        let child_path = format!("{full_path}\\{child}");
        delete_tree_hkcu(&child_path)?;
    }

    let wide = to_wide_null(full_path);
    let status = unsafe { RegDeleteKeyW(HKEY_CURRENT_USER, wide.as_ptr()) };
    if status == ERROR_SUCCESS || status == ERROR_FILE_NOT_FOUND {
        Ok(())
    } else {
        Err(TrayError::Io(format!(
            "删除注册表键失败 ({full_path}): WinError {status}"
        )))
    }
}

#[derive(Debug, Default, Clone, Copy)]
pub struct WinRegistry;

impl RegistryStore for WinRegistry {
    fn list_entries(&self) -> Result<Vec<RawEntry>, TrayError> {
        let root = match open_hkcu(REGISTRY_ROOT, KEY_READ) {
            Ok(guard) => guard,
            Err(code) if code == ERROR_FILE_NOT_FOUND => return Ok(Vec::new()),
            Err(code) => {
                return Err(TrayError::Io(format!(
                    "无法读取通知区注册表: WinError {code}"
                )))
            }
        };

        let subkeys = enum_subkeys(root.0);
        let mut entries = Vec::with_capacity(subkeys.len());
        for key_name in subkeys {
            let sub_path = format!("{REGISTRY_ROOT}\\{key_name}");
            match open_hkcu(&sub_path, KEY_READ) {
                Ok(sub) => {
                    entries.push(RawEntry {
                        key: key_name,
                        executable_path: query_value(sub.0, "ExecutablePath"),
                        initial_tooltip: query_value(sub.0, "InitialTooltip"),
                        uid: query_value(sub.0, "UID"),
                        icon_guid: query_value(sub.0, "IconGuid"),
                        icon_snapshot: query_value(sub.0, "IconSnapshot"),
                    });
                }
                Err(_) => {
                    entries.push(RawEntry {
                        key: key_name,
                        ..Default::default()
                    });
                }
            }
        }
        Ok(entries)
    }

    fn read_executable_path(&self, key_name: &str) -> Result<Option<String>, TrayError> {
        if !safe_key(key_name) {
            return Err(TrayError::UnsafeKey(key_name.to_string()));
        }
        let sub_path = format!("{REGISTRY_ROOT}\\{key_name}");
        let sub = open_hkcu(&sub_path, KEY_READ)
            .map_err(|code| TrayError::Io(format!("读取登记失败 ({key_name}): WinError {code}")))?;
        let text = match query_value(sub.0, "ExecutablePath") {
            Some(RegValue::Sz(s)) | Some(RegValue::ExpandSz(s)) => Some(s),
            _ => None,
        };
        Ok(text)
    }

    fn delete_key_tree(&self, key_name: &str) -> Result<(), TrayError> {
        if !safe_key(key_name) {
            return Err(TrayError::UnsafeKey(key_name.to_string()));
        }
        let full_path = format!("{REGISTRY_ROOT}\\{key_name}");
        if let Err(code) = open_hkcu(&full_path, KEY_WRITE) {
            if code == ERROR_FILE_NOT_FOUND {
                return Ok(());
            }
        }
        delete_tree_hkcu(&full_path)
    }
}
