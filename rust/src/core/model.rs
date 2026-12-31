use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Presence {
    Gone,
    Unknown,
    Present,
}

impl Presence {
    pub fn label(self) -> &'static str {
        match self {
            Presence::Gone => "已消失",
            Presence::Unknown => "未知",
            Presence::Present => "还在",
        }
    }

    pub fn sort_rank(self) -> u8 {
        match self {
            Presence::Gone => 0,
            Presence::Unknown => 1,
            Presence::Present => 2,
        }
    }
}

impl fmt::Display for Presence {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.label())
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PathView {
    pub text: String,
    pub checked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RegValue {
    Sz(String),
    ExpandSz(String),
    Dword(u32),
    Binary(Vec<u8>),
    Other,
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct RawEntry {
    pub key: String,
    pub executable_path: Option<RegValue>,
    pub initial_tooltip: Option<RegValue>,
    pub uid: Option<RegValue>,
    pub icon_guid: Option<RegValue>,
    pub icon_snapshot: Option<RegValue>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TrayRecord {
    pub key: String,
    pub name: String,
    pub state: Presence,
    pub path: String,
    pub uid: String,
    pub icon_guid: String,
    pub snapshot: Vec<u8>,
    search_text: String,
}

impl TrayRecord {
    pub fn new(
        key: String,
        name: String,
        state: Presence,
        path: String,
        uid: String,
        icon_guid: String,
        snapshot: Vec<u8>,
    ) -> Self {
        let mut record = Self {
            key,
            name,
            state,
            path,
            uid,
            icon_guid,
            snapshot,
            search_text: String::new(),
        };
        record.search_text = record.build_search_blob();
        record
    }

    pub fn can_delete(&self) -> bool {
        self.state == Presence::Gone
    }

    pub fn pair(&self) -> &str {
        if self.path.is_empty() {
            return "—";
        }
        let base = basename_win(&self.path);
        if base.is_empty() {
            &self.path
        } else {
            base
        }
    }

    pub fn list_pair(&self) -> String {
        let mark = if !self.uid.is_empty() {
            format!("UID {}", self.uid)
        } else if !self.icon_guid.is_empty() {
            self.icon_guid.clone()
        } else {
            self.key.clone()
        };
        let base = self.pair();
        if base == "—" {
            return if mark.is_empty() {
                base.to_string()
            } else {
                mark
            };
        }
        if !mark.is_empty() {
            format!("{base}  {mark}")
        } else {
            base.to_string()
        }
    }

    pub fn confirm_name(&self) -> String {
        if !self.uid.is_empty() {
            format!("{}（UID {}）", self.name, self.uid)
        } else if !self.icon_guid.is_empty() {
            format!("{}（{}）", self.name, self.icon_guid)
        } else if !self.key.is_empty() {
            format!("{}（{}）", self.name, self.key)
        } else {
            self.name.clone()
        }
    }

    pub fn identity_text(&self) -> String {
        let mut lines = Vec::new();
        if !self.uid.is_empty() {
            lines.push(format!("UID {}", self.uid));
        }
        if !self.icon_guid.is_empty() {
            lines.push(self.icon_guid.clone());
        }
        if !self.key.is_empty() {
            lines.push(self.key.clone());
        }
        lines.join("\n")
    }

    pub fn search_blob(&self) -> &str {
        &self.search_text
    }

    fn build_search_blob(&self) -> String {
        [
            self.name.as_str(),
            self.path.as_str(),
            &self.list_pair(),
            self.state.label(),
            self.uid.as_str(),
            self.icon_guid.as_str(),
            self.key.as_str(),
        ]
        .join(" ")
        .to_lowercase()
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DeletePlan {
    pub delete: Vec<String>,
    pub skipped: Vec<(String, Presence)>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DeleteResult {
    pub removed: usize,
    pub failed: Vec<(String, String)>,
}

pub fn basename_win(path: &str) -> &str {
    let trimmed = path.trim_end_matches(['\\', '/']);
    match trimmed.rsplit_once(['\\', '/']) {
        Some((_, tail)) => tail,
        None => trimmed,
    }
}
