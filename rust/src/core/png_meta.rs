const PNG_MAGIC: &[u8; 8] = b"\x89PNG\r\n\x1a\n";

pub fn snapshot_png(blob: &[u8]) -> Option<&[u8]> {
    if blob.len() < 24 || &blob[..8] != PNG_MAGIC || &blob[12..16] != b"IHDR" {
        return None;
    }
    Some(blob)
}

pub fn png_size(blob: &[u8]) -> Option<(u32, u32)> {
    let png = snapshot_png(blob)?;
    let width = u32::from_be_bytes([png[16], png[17], png[18], png[19]]);
    let height = u32::from_be_bytes([png[20], png[21], png[22], png[23]]);
    if width == 0 || height == 0 {
        return None;
    }
    Some((width, height))
}

pub fn fit_factor(width: u32, height: u32, limit: u32) -> u32 {
    let side = width.max(height).max(1);
    let lim = limit.max(1);
    side.div_ceil(lim).max(1)
}
