use std::cell::RefCell;
use std::collections::HashMap;

use super::model::{PathView, Presence};
use super::ports::{FileMeta, StatError, SysEnv};

pub fn strip_path(path: &str) -> String {
    let mut text = path.trim().trim_matches('"').trim().to_string();
    while text.len() > 3 && (text.ends_with('\\') || text.ends_with('/')) {
        text.pop();
    }
    text
}

pub fn is_unc(path: &str) -> bool {
    path.starts_with(r"\\")
}

pub fn is_absolute_win(path: &str) -> bool {
    if is_unc(path) {
        return path.len() > 2;
    }
    let bytes = path.as_bytes();
    bytes.len() >= 3 && bytes[1] == b':' && (bytes[2] == b'\\' || bytes[2] == b'/')
}

pub fn drive_root(path: &str) -> Option<String> {
    if is_unc(path) {
        return None;
    }
    let bytes = path.as_bytes();
    if bytes.len() < 2 || bytes[1] != b':' || !bytes[0].is_ascii_alphabetic() {
        return None;
    }
    Some(format!("{}\\", &path[..2]))
}

pub fn expand_path<E: SysEnv + ?Sized>(path: &str, env: &E) -> PathView {
    let stripped = strip_path(path);
    let expanded = env.expand_env(&stripped);
    let raw = strip_path(&expanded);
    if raw.is_empty() || raw.contains('%') {
        return PathView {
            text: raw,
            checked: false,
        };
    }

    let bytes = raw.as_bytes();
    if raw.len() > 38
        && raw.is_char_boundary(38)
        && bytes[0] == b'{'
        && bytes[37] == b'}'
    {
        let guid = &raw[1..37];
        let rest = raw[38..].trim_start_matches(['\\', '/']);
        let Some(root) = env.known_folder(guid) else {
            return PathView {
                text: raw,
                checked: false,
            };
        };
        let full = if rest.is_empty() {
            root
        } else {
            format!("{}\\{}", root.trim_end_matches(['\\', '/']), rest)
        };
        let checked = is_absolute_win(&full);
        return PathView { text: full, checked };
    }

    if !is_absolute_win(&raw) {
        return PathView {
            text: raw,
            checked: false,
        };
    }

    PathView {
        text: raw,
        checked: true,
    }
}

fn missing_means_gone(winerror: Option<i32>) -> bool {
    match winerror {
        None => true,
        Some(code) => code == 2 || code == 3,
    }
}

fn reparse_present<E: SysEnv + ?Sized>(path: &str, env: &E) -> bool {
    match env.lstat(path) {
        Ok(meta) => meta.is_reparse_point,
        Err(_) => false,
    }
}

pub fn presence<E: SysEnv + ?Sized>(view: &PathView, env: &E) -> Presence {
    if !view.checked || view.text.is_empty() {
        return Presence::Unknown;
    }
    let path = &view.text;
    if is_unc(path) {
        return Presence::Unknown;
    }
    let Some(root) = drive_root(path) else {
        return Presence::Unknown;
    };
    if !env.drive_ready(&root) {
        return Presence::Unknown;
    }

    match env.stat(path) {
        Err(StatError::NotFound { winerror }) => {
            if !missing_means_gone(winerror) {
                return Presence::Unknown;
            }
            if reparse_present(path, env) {
                return Presence::Unknown;
            }
            Presence::Gone
        }
        Err(StatError::Other { .. }) => Presence::Unknown,
        Ok(meta) => {
            if meta.is_reparse_point {
                Presence::Unknown
            } else if meta.is_regular_file {
                Presence::Present
            } else {
                Presence::Unknown
            }
        }
    }
}

pub struct CachedEnv<'a, E: SysEnv + ?Sized> {
    inner: &'a E,
    known_folders: RefCell<HashMap<String, Option<String>>>,
    drives: RefCell<HashMap<String, bool>>,
    stats: RefCell<HashMap<String, Result<FileMeta, StatError>>>,
    lstats: RefCell<HashMap<String, Result<FileMeta, StatError>>>,
    views: RefCell<HashMap<String, PathView>>,
}

impl<'a, E: SysEnv + ?Sized> CachedEnv<'a, E> {
    pub fn new(inner: &'a E) -> Self {
        Self {
            inner,
            known_folders: RefCell::new(HashMap::new()),
            drives: RefCell::new(HashMap::new()),
            stats: RefCell::new(HashMap::new()),
            lstats: RefCell::new(HashMap::new()),
            views: RefCell::new(HashMap::new()),
        }
    }

    pub fn expand_cached(&self, path: &str) -> PathView {
        if let Some(view) = self.views.borrow().get(path) {
            return view.clone();
        }
        let view = expand_path(path, self);
        self.views
            .borrow_mut()
            .insert(path.to_string(), view.clone());
        view
    }
}

impl<'a, E: SysEnv + ?Sized> SysEnv for CachedEnv<'a, E> {
    fn expand_env(&self, raw: &str) -> String {
        self.inner.expand_env(raw)
    }

    fn known_folder(&self, guid: &str) -> Option<String> {
        if let Some(hit) = self.known_folders.borrow().get(guid) {
            return hit.clone();
        }
        let val = self.inner.known_folder(guid);
        self.known_folders
            .borrow_mut()
            .insert(guid.to_string(), val.clone());
        val
    }

    fn drive_ready(&self, root: &str) -> bool {
        if let Some(&hit) = self.drives.borrow().get(root) {
            return hit;
        }
        let val = self.inner.drive_ready(root);
        self.drives.borrow_mut().insert(root.to_string(), val);
        val
    }

    fn stat(&self, path: &str) -> Result<FileMeta, StatError> {
        if let Some(hit) = self.stats.borrow().get(path) {
            return hit.clone();
        }
        let val = self.inner.stat(path);
        self.stats
            .borrow_mut()
            .insert(path.to_string(), val.clone());
        val
    }

    fn lstat(&self, path: &str) -> Result<FileMeta, StatError> {
        if let Some(hit) = self.lstats.borrow().get(path) {
            return hit.clone();
        }
        let val = self.inner.lstat(path);
        self.lstats
            .borrow_mut()
            .insert(path.to_string(), val.clone());
        val
    }
}
