use super::model::{
    basename_win, DeletePlan, DeleteResult, Presence, RawEntry, RegValue, TrayRecord,
};
use super::path::{presence, CachedEnv};
use super::png_meta::snapshot_png;
use super::ports::{RegistryStore, SysEnv, TrayError};

pub fn safe_key(name: &str) -> bool {
    if name.is_empty() || name == "." || name == ".." {
        return false;
    }
    !name.chars().any(|c| matches!(c, '\\' | '/' | '\0'))
}

fn reg_text(val: Option<&RegValue>) -> String {
    match val {
        Some(RegValue::Sz(s)) | Some(RegValue::ExpandSz(s)) => s.clone(),
        _ => String::new(),
    }
}

fn uid_text(val: Option<&RegValue>) -> String {
    match val {
        Some(RegValue::Dword(v)) => v.to_string(),
        _ => String::new(),
    }
}

fn snapshot_bytes(val: Option<&RegValue>) -> Vec<u8> {
    match val {
        Some(RegValue::Binary(bytes)) => snapshot_png(bytes).map(|b| b.to_vec()).unwrap_or_default(),
        _ => Vec::new(),
    }
}

fn record_from_entry<E: SysEnv + ?Sized>(entry: &RawEntry, env: &CachedEnv<'_, E>) -> TrayRecord {
    let executable = reg_text(entry.executable_path.as_ref());
    let tooltip = reg_text(entry.initial_tooltip.as_ref()).trim().to_string();
    let view = env.expand_cached(&executable);
    let state = presence(&view, env);
    let shown = if !view.text.is_empty() {
        view.text
    } else {
        executable
    };
    let base = if !shown.is_empty() {
        basename_win(&shown)
    } else {
        ""
    };
    let name = if !tooltip.is_empty() {
        tooltip
    } else if !base.is_empty() {
        base.to_string()
    } else if !entry.key.is_empty() {
        entry.key.clone()
    } else {
        "—".to_string()
    };

    TrayRecord::new(
        entry.key.clone(),
        name,
        state,
        shown,
        uid_text(entry.uid.as_ref()),
        reg_text(entry.icon_guid.as_ref()).trim().to_string(),
        snapshot_bytes(entry.icon_snapshot.as_ref()),
    )
}

pub fn records_from_entries<E: SysEnv + ?Sized>(entries: &[RawEntry], env: &E) -> Vec<TrayRecord> {
    let cached = CachedEnv::new(env);
    let mut found: Vec<TrayRecord> = entries
        .iter()
        .map(|entry| record_from_entry(entry, &cached))
        .collect();

    found.sort_by(|a, b| {
        a.state
            .sort_rank()
            .cmp(&b.state.sort_rank())
            .then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase()))
            .then_with(|| a.key.to_lowercase().cmp(&b.key.to_lowercase()))
    });
    found
}

pub fn load_records<R: RegistryStore + ?Sized, E: SysEnv + ?Sized>(
    registry: &R,
    env: &E,
) -> Result<Vec<TrayRecord>, TrayError> {
    let entries = registry.list_entries()?;
    Ok(records_from_entries(&entries, env))
}

pub fn plan_deletes<R: RegistryStore + ?Sized, E: SysEnv + ?Sized>(
    keys: &[String],
    registry: &R,
    env: &E,
) -> Result<DeletePlan, TrayError> {
    for name in keys {
        if !safe_key(name) {
            return Err(TrayError::UnsafeKey(name.clone()));
        }
    }

    let cached = CachedEnv::new(env);
    let mut delete = Vec::new();
    let mut skipped = Vec::new();

    for name in keys {
        let raw = match registry.read_executable_path(name) {
            Ok(Some(path)) => path,
            Ok(None) => String::new(),
            Err(_) => {
                skipped.push((name.clone(), Presence::Unknown));
                continue;
            }
        };
        let view = cached.expand_cached(&raw);
        let state = presence(&view, &cached);
        if state == Presence::Gone {
            delete.push(name.clone());
        } else {
            skipped.push((name.clone(), state));
        }
    }

    Ok(DeletePlan { delete, skipped })
}

pub fn delete_keys<R: RegistryStore + ?Sized>(
    keys: &[String],
    registry: &R,
) -> Result<DeleteResult, TrayError> {
    for name in keys {
        if !safe_key(name) {
            return Err(TrayError::UnsafeKey(name.clone()));
        }
    }

    let mut removed = 0usize;
    let mut failed = Vec::new();
    for name in keys {
        match registry.delete_key_tree(name) {
            Ok(()) => removed += 1,
            Err(err) => failed.push((name.clone(), err.to_string())),
        }
    }

    Ok(DeleteResult { removed, failed })
}
