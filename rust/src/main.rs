#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod ui;

use std::env;
use std::fs;
use std::panic;
use std::path::PathBuf;
use std::process::ExitCode;

use iced::{window, Size};

use traydex::core::ops::load_records;
use traydex::identity::{APP_ID, APP_TITLE};
use traydex::win::{show_error, WinRegistry, WinSysEnv};

use ui::app::App;
use ui::theme;

fn error_log_path() -> PathBuf {
    let dir = env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))
        .unwrap_or_else(|| PathBuf::from("."));
    dir.join(format!("{APP_ID}-error.log"))
}

fn install_panic_hook() {
    panic::set_hook(Box::new(|info| {
        let log_path = error_log_path();
        let detail = format!("Traydex panic:\n{info}\n");
        let _ = fs::write(&log_path, &detail);
        show_error(
            APP_TITLE,
            &format!("程序异常退出:\n{info}\n\n日志: {}", log_path.display()),
        );
    }));
}

fn run_dump() -> ExitCode {
    match load_records(&WinRegistry, &WinSysEnv) {
        Ok(records) => {
            for r in &records {
                println!(
                    "[{}] {} | {} | {}",
                    r.state.label(),
                    r.name,
                    r.list_pair(),
                    if r.path.is_empty() { "—" } else { &r.path }
                );
            }
            println!("共 {} 条", records.len());
            ExitCode::SUCCESS
        }
        Err(err) => {
            eprintln!("读取失败: {err}");
            ExitCode::FAILURE
        }
    }
}

fn main() -> ExitCode {
    install_panic_hook();

    if env::args().any(|a| a == "--dump") {
        return run_dump();
    }

    let result = iced::application(App::title, App::update, App::view)
        .subscription(App::subscription)
        .theme(App::theme)
        .default_font(theme::FONT_CJK)
        .window(window::Settings {
            size: Size::new(theme::WINDOW_W, theme::WINDOW_H),
            min_size: Some(Size::new(theme::WINDOW_MIN_W, theme::WINDOW_MIN_H)),
            ..Default::default()
        })
        .run_with(App::new);

    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            let log_path = error_log_path();
            let _ = fs::write(&log_path, format!("{err:#?}\n"));
            show_error(
                APP_TITLE,
                &format!("启动失败:\n{err}\n\n{}", log_path.display()),
            );
            ExitCode::FAILURE
        }
    }
}
