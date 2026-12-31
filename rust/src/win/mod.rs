#[cfg(windows)]
pub mod dialog;
#[cfg(windows)]
pub mod explorer;
#[cfg(windows)]
pub mod fs;
#[cfg(windows)]
pub mod registry;

#[cfg(windows)]
pub use dialog::{confirm_yes_no, show_error};
#[cfg(windows)]
pub use explorer::WinShell;
#[cfg(windows)]
pub use fs::WinSysEnv;
#[cfg(windows)]
pub use registry::WinRegistry;

#[cfg(not(windows))]
mod stub {
    use crate::core::model::RawEntry;
    use crate::core::ports::{FileMeta, RegistryStore, ShellControl, StatError, SysEnv, TrayError};

    #[derive(Debug, Default, Clone, Copy)]
    pub struct WinSysEnv;

    impl SysEnv for WinSysEnv {
        fn expand_env(&self, raw: &str) -> String {
            raw.to_string()
        }
        fn known_folder(&self, _guid: &str) -> Option<String> {
            None
        }
        fn drive_ready(&self, _root: &str) -> bool {
            false
        }
        fn stat(&self, _path: &str) -> Result<FileMeta, StatError> {
            Err(StatError::Other {
                message: "Windows only".to_string(),
            })
        }
        fn lstat(&self, _path: &str) -> Result<FileMeta, StatError> {
            Err(StatError::Other {
                message: "Windows only".to_string(),
            })
        }
    }

    #[derive(Debug, Default, Clone, Copy)]
    pub struct WinRegistry;

    impl RegistryStore for WinRegistry {
        fn list_entries(&self) -> Result<Vec<RawEntry>, TrayError> {
            Ok(Vec::new())
        }
        fn read_executable_path(&self, _key_name: &str) -> Result<Option<String>, TrayError> {
            Err(TrayError::Io("仅支持 Windows 注册表".to_string()))
        }
        fn delete_key_tree(&self, _key_name: &str) -> Result<(), TrayError> {
            Err(TrayError::Io("仅支持 Windows 注册表".to_string()))
        }
    }

    #[derive(Debug, Default, Clone, Copy)]
    pub struct WinShell;

    impl ShellControl for WinShell {
        fn restart_explorer(&self) -> Result<(), TrayError> {
            Err(TrayError::Io("仅支持 Windows 资源管理器".to_string()))
        }
    }

    pub fn confirm_yes_no(_title: &str, _message: &str) -> bool {
        false
    }

    pub fn show_error(_title: &str, _message: &str) {}
}

#[cfg(not(windows))]
pub use stub::{confirm_yes_no, show_error, WinRegistry, WinShell, WinSysEnv};
