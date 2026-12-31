use thiserror::Error;

use super::model::RawEntry;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FileMeta {
    pub is_regular_file: bool,
    pub is_reparse_point: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum StatError {
    #[error("file not found (winerror={winerror:?})")]
    NotFound { winerror: Option<i32> },
    #[error("os error: {message}")]
    Other { message: String },
}

#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum TrayError {
    #[error("拒绝操作不安全的登记名: {0:?}")]
    UnsafeKey(String),
    #[error("拒绝删除不安全的子键: {0:?}")]
    UnsafeSubkey(String),
    #[error("{0}")]
    Io(String),
}

pub trait SysEnv {
    fn expand_env(&self, raw: &str) -> String;
    fn known_folder(&self, guid: &str) -> Option<String>;
    fn drive_ready(&self, root: &str) -> bool;
    fn stat(&self, path: &str) -> Result<FileMeta, StatError>;
    fn lstat(&self, path: &str) -> Result<FileMeta, StatError>;
}

pub trait RegistryStore {
    fn list_entries(&self) -> Result<Vec<RawEntry>, TrayError>;
    fn read_executable_path(&self, key_name: &str) -> Result<Option<String>, TrayError>;
    fn delete_key_tree(&self, key_name: &str) -> Result<(), TrayError>;
}

pub trait ShellControl {
    fn restart_explorer(&self) -> Result<(), TrayError>;
}
