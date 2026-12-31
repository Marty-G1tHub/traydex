use std::env;
use std::fs;
use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-changed=../dpi.manifest");
    println!("cargo:rerun-if-changed=../tray.ico");

    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }

    #[cfg(windows)]
    {
        let version = env::var("CARGO_PKG_VERSION").unwrap_or_else(|_| "0.0.0".to_string());
        let mut parts: Vec<String> = version.split('.').map(|s| s.to_string()).collect();
        while parts.len() < 4 {
            parts.push("0".to_string());
        }
        let win_ver = parts[..4].join(".");

        let manifest_src =
            fs::read_to_string("../dpi.manifest").expect("missing ../dpi.manifest");
        let manifest_rendered = manifest_src.replace("@@VERSION@@", &win_ver);

        let out_dir = PathBuf::from(env::var("OUT_DIR").expect("missing OUT_DIR"));
        let manifest_path = out_dir.join("traydex.manifest");
        fs::write(&manifest_path, manifest_rendered).expect("failed to write manifest");

        let mut res = winresource::WindowsResource::new();
        res.set_icon("../tray.ico");
        res.set_manifest_file(manifest_path.to_str().expect("invalid manifest path"));
        res.compile().expect("failed to compile Windows resources");
    }
}
