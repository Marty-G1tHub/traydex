use super::model::{Presence, TrayRecord};

pub fn matches(item: &TrayRecord, query: &str, only_gone: bool) -> bool {
    if only_gone && item.state != Presence::Gone {
        return false;
    }
    let text = query.trim().to_lowercase();
    if text.is_empty() {
        return true;
    }
    item.search_blob().contains(&text)
}

pub fn selection_index(keys: &[String], keep_key: &str) -> Option<usize> {
    if keys.is_empty() {
        return None;
    }
    if !keep_key.is_empty() {
        return keys.iter().position(|k| k == keep_key);
    }
    Some(0)
}

pub fn visible_row_range(
    top: f32,
    height: f32,
    row: f32,
    count: usize,
    pad: usize,
) -> (usize, usize) {
    if count == 0 || row <= 0.0 {
        return (0, 0);
    }
    let top = top.max(0.0);
    let height = height.max(0.0);
    let first = ((top / row).floor() as usize).saturating_sub(pad).min(count);
    let last = ((((top + height) / row).floor() as usize) + pad + 1)
        .min(count)
        .max(first);
    (first, last)
}
