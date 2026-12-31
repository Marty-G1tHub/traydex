use std::cell::{Cell, RefCell};
use std::collections::{HashMap, HashSet};

use traydex::core::model::{Presence, RawEntry, RegValue};
use traydex::core::ops::{delete_keys, plan_deletes, records_from_entries, safe_key};
use traydex::core::path::{expand_path, presence};
use traydex::core::png_meta::{fit_factor, png_size, snapshot_png};
use traydex::core::ports::{FileMeta, RegistryStore, StatError, SysEnv, TrayError};
use traydex::core::query::{matches, selection_index, visible_row_range};

#[derive(Default)]
struct FakeEnv {
    env_vars: HashMap<String, String>,
    known_folders: HashMap<String, String>,
    online_drives: HashSet<String>,
    stats: HashMap<String, Result<FileMeta, StatError>>,
    lstats: HashMap<String, Result<FileMeta, StatError>>,
    stat_calls: Cell<usize>,
    known_folder_calls: Cell<usize>,
    drive_calls: Cell<usize>,
}

impl FakeEnv {
    fn with_c_online() -> Self {
        let mut env = Self::default();
        env.online_drives.insert("C:\\".to_string());
        env
    }
}

impl SysEnv for FakeEnv {
    fn expand_env(&self, raw: &str) -> String {
        let mut out = raw.to_string();
        for (k, v) in &self.env_vars {
            out = out.replace(&format!("%{k}%"), v);
        }
        out
    }

    fn known_folder(&self, guid: &str) -> Option<String> {
        self.known_folder_calls.set(self.known_folder_calls.get() + 1);
        self.known_folders.get(guid).cloned()
    }

    fn drive_ready(&self, root: &str) -> bool {
        self.drive_calls.set(self.drive_calls.get() + 1);
        self.online_drives.contains(root)
    }

    fn stat(&self, path: &str) -> Result<FileMeta, StatError> {
        self.stat_calls.set(self.stat_calls.get() + 1);
        self.stats.get(path).cloned().unwrap_or(Err(StatError::NotFound {
            winerror: Some(2),
        }))
    }

    fn lstat(&self, path: &str) -> Result<FileMeta, StatError> {
        self.lstats.get(path).cloned().unwrap_or(Err(StatError::NotFound {
            winerror: Some(2),
        }))
    }
}

#[derive(Default)]
struct FakeRegistry {
    paths: HashMap<String, Option<String>>,
    deleted: RefCell<Vec<String>>,
}

impl RegistryStore for FakeRegistry {
    fn list_entries(&self) -> Result<Vec<RawEntry>, TrayError> {
        Ok(Vec::new())
    }

    fn read_executable_path(&self, key_name: &str) -> Result<Option<String>, TrayError> {
        self.paths
            .get(key_name)
            .cloned()
            .ok_or_else(|| TrayError::Io("not found".to_string()))
    }

    fn delete_key_tree(&self, key_name: &str) -> Result<(), TrayError> {
        self.deleted.borrow_mut().push(key_name.to_string());
        Ok(())
    }
}

fn reg_file() -> FileMeta {
    FileMeta {
        is_regular_file: true,
        is_reparse_point: false,
    }
}

#[test]
fn unresolved_known_folder_and_unexpanded_env_are_unknown() {
    let env = FakeEnv::with_c_online();
    let v1 = expand_path(r"{11111111-2222-3333-4444-555555555555}\app.exe", &env);
    assert!(!v1.checked);
    assert_eq!(presence(&v1, &env), Presence::Unknown);

    let v2 = expand_path(r"%UNKNOWN_VAR%\app.exe", &env);
    assert!(!v2.checked);
    assert_eq!(presence(&v2, &env), Presence::Unknown);
}

#[test]
fn missing_file_winerror_2_and_3_on_online_drive_is_gone() {
    let mut env = FakeEnv::with_c_online();
    env.stats.insert(
        r"C:\Apps\old.exe".to_string(),
        Err(StatError::NotFound { winerror: Some(2) }),
    );
    env.stats.insert(
        r"C:\NoDir\old.exe".to_string(),
        Err(StatError::NotFound { winerror: Some(3) }),
    );
    env.stats.insert(
        r"C:\Apps\weird.exe".to_string(),
        Err(StatError::NotFound { winerror: Some(5) }),
    );

    assert_eq!(
        presence(&expand_path(r"C:\Apps\old.exe", &env), &env),
        Presence::Gone
    );
    assert_eq!(
        presence(&expand_path(r"C:\NoDir\old.exe", &env), &env),
        Presence::Gone
    );
    assert_eq!(
        presence(&expand_path(r"C:\Apps\weird.exe", &env), &env),
        Presence::Unknown
    );
}

#[test]
fn unc_offline_drive_directory_and_reparse_point_are_unknown() {
    let mut env = FakeEnv::with_c_online();
    env.stats.insert(
        r"C:\Folder".to_string(),
        Ok(FileMeta {
            is_regular_file: false,
            is_reparse_point: false,
        }),
    );
    env.lstats.insert(
        r"C:\WindowsApps\alias.exe".to_string(),
        Ok(FileMeta {
            is_regular_file: false,
            is_reparse_point: true,
        }),
    );

    assert_eq!(
        presence(&expand_path(r"\\server\share\app.exe", &env), &env),
        Presence::Unknown
    );
    assert_eq!(
        presence(&expand_path(r"D:\Apps\app.exe", &env), &env),
        Presence::Unknown
    );
    assert_eq!(
        presence(&expand_path(r"C:\Folder", &env), &env),
        Presence::Unknown
    );
    assert_eq!(
        presence(&expand_path(r"C:\WindowsApps\alias.exe", &env), &env),
        Presence::Unknown
    );
}

#[test]
fn one_thousand_duplicate_paths_stat_once() {
    let mut env = FakeEnv::with_c_online();
    env.stats
        .insert(r"C:\Apps\demo.exe".to_string(), Ok(reg_file()));

    let entries: Vec<RawEntry> = (0..1000)
        .map(|i| RawEntry {
            key: format!("k{i}"),
            executable_path: Some(RegValue::Sz(r"C:\Apps\demo.exe".to_string())),
            ..Default::default()
        })
        .collect();

    let records = records_from_entries(&entries, &env);
    assert_eq!(records.len(), 1000);
    assert_eq!(env.stat_calls.get(), 1);
    assert_eq!(env.drive_calls.get(), 1);
}

#[test]
fn plan_deletes_skips_restored_file_and_deletes_still_gone() {
    let mut env = FakeEnv::with_c_online();
    env.stats
        .insert(r"C:\Apps\came_back.exe".to_string(), Ok(reg_file()));

    let mut reg = FakeRegistry::default();
    reg.paths.insert(
        "k_restored".to_string(),
        Some(r"C:\Apps\came_back.exe".to_string()),
    );
    reg.paths
        .insert("k_gone".to_string(), Some(r"C:\Apps\missing.exe".to_string()));

    let plan = plan_deletes(
        &["k_restored".to_string(), "k_gone".to_string()],
        &reg,
        &env,
    )
    .expect("plan should succeed");

    assert_eq!(plan.delete, vec!["k_gone".to_string()]);
    assert_eq!(
        plan.skipped,
        vec![("k_restored".to_string(), Presence::Present)]
    );

    let res = delete_keys(&plan.delete, &reg).expect("delete should succeed");
    assert_eq!(res.removed, 1);
    assert_eq!(*reg.deleted.borrow(), vec!["k_gone".to_string()]);
}

#[test]
fn unsafe_keys_are_rejected_without_deleting_anything() {
    assert!(!safe_key(""));
    assert!(!safe_key("."));
    assert!(!safe_key(".."));
    assert!(!safe_key(r"a\b"));
    assert!(!safe_key("a/b"));
    assert!(!safe_key("a\0b"));
    assert!(safe_key("1234567890"));

    let reg = FakeRegistry::default();
    let err = delete_keys(&["good".to_string(), r"bad\key".to_string()], &reg).unwrap_err();
    assert!(matches!(err, TrayError::UnsafeKey(_)));
    assert!(reg.deleted.borrow().is_empty());
}

#[test]
fn sorting_selection_filter_and_png_helpers() {
    let mut env = FakeEnv::with_c_online();
    env.stats
        .insert(r"C:\Apps\live.exe".to_string(), Ok(reg_file()));

    let entries = vec![
        RawEntry {
            key: "k_live".to_string(),
            executable_path: Some(RegValue::Sz(r"C:\Apps\live.exe".to_string())),
            initial_tooltip: Some(RegValue::Sz("Alpha".to_string())),
            uid: Some(RegValue::Dword(7)),
            ..Default::default()
        },
        RawEntry {
            key: "k_gone".to_string(),
            executable_path: Some(RegValue::Sz(r"C:\Apps\dead.exe".to_string())),
            initial_tooltip: Some(RegValue::Sz("Zeta".to_string())),
            ..Default::default()
        },
    ];

    let recs = records_from_entries(&entries, &env);
    assert_eq!(recs[0].state, Presence::Gone);
    assert_eq!(recs[1].state, Presence::Present);
    assert!(matches(&recs[0], "dead.exe", true));
    assert!(!matches(&recs[1], "Alpha", true));
    assert!(matches(&recs[1], "uid 7", false));

    let keys: Vec<String> = recs.iter().map(|r| r.key.clone()).collect();
    assert_eq!(selection_index(&keys, ""), Some(0));
    assert_eq!(selection_index(&keys, "k_live"), Some(1));
    assert_eq!(selection_index(&keys, "missing"), None);
    assert_eq!(visible_row_range(0.0, 560.0, 56.0, 100, 2), (0, 13));

    let mut png = Vec::new();
    png.extend_from_slice(b"\x89PNG\r\n\x1a\n");
    png.extend_from_slice(&13u32.to_be_bytes());
    png.extend_from_slice(b"IHDR");
    png.extend_from_slice(&96u32.to_be_bytes());
    png.extend_from_slice(&48u32.to_be_bytes());
    assert!(snapshot_png(&png).is_some());
    assert_eq!(png_size(&png), Some((96, 48)));
    assert_eq!(fit_factor(96, 48, 48), 2);
}
