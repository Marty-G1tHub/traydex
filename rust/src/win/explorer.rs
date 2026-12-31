use std::os::windows::process::CommandExt;
use std::process::Command;
use std::thread;
use std::time::Duration;

use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;

use crate::core::ports::{ShellControl, TrayError};

const EXPLORER_POLL_STEPS: usize = 5;
const EXPLORER_POLL_DELAY: Duration = Duration::from_millis(400);

#[derive(Debug, Default, Clone, Copy)]
pub struct WinShell;

impl ShellControl for WinShell {
    fn restart_explorer(&self) -> Result<(), TrayError> {
        let kill = Command::new("taskkill")
            .args(["/F", "/IM", "explorer.exe"])
            .creation_flags(CREATE_NO_WINDOW)
            .output();

        for _ in 0..EXPLORER_POLL_STEPS {
            thread::sleep(EXPLORER_POLL_DELAY);
            if let Ok(probe) = Command::new("tasklist")
                .args(["/NH", "/FI", "IMAGENAME eq explorer.exe"])
                .creation_flags(CREATE_NO_WINDOW)
                .output()
            {
                let out = String::from_utf8_lossy(&probe.stdout).to_lowercase();
                if out.contains("explorer.exe") {
                    return Ok(());
                }
            }
        }

        Command::new("explorer.exe")
            .creation_flags(CREATE_NO_WINDOW)
            .spawn()
            .map(|_| ())
            .map_err(|err| {
                let detail = kill
                    .ok()
                    .map(|o| String::from_utf8_lossy(&o.stderr).trim().to_string())
                    .unwrap_or_default();
                if detail.is_empty() {
                    TrayError::Io(format!("没能重开资源管理器。{err}"))
                } else {
                    TrayError::Io(format!("没能重开资源管理器。{detail}"))
                }
            })
    }
}
