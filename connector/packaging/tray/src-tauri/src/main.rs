// DMW Connector tray (F50): a thin launcher around the single-executable connector (F47).
// Built provisionally, awaiting acceptance (docs/plans/connector-installer.md CI-9).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod connector;
mod links;
mod tray;

use tauri::Manager;
use tauri_plugin_deep_link::DeepLinkExt;

fn main() {
    tauri::Builder::default()
        // First: a second start, or a link on Windows and Linux, reaches the running tray.
        .plugin(tauri_plugin_single_instance::init(|_app, _argv, _cwd| {}))
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, Some(vec!["--autostarted"])))
        .manage(connector::ConnectorProcess::new())
        .setup(|app| {
            let handle = app.handle().clone();
            tray::start_at_sign_in_on_first_run(&handle);
            tray::create(&handle)?;
            connector::start(&handle);
            let on_link = handle.clone();
            app.deep_link().on_open_url(move |event| {
                for link in event.urls() {
                    links::open(&on_link, &link);
                }
            });
            if let Ok(Some(started_with)) = app.deep_link().get_current() {
                for link in started_with {
                    links::open(&handle, &link);
                }
            }
            if std::env::var_os("DMW_TRAY_SCREENSHOT").is_some() {
                show_menu_for_screenshot(&handle);
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("the DMW Connector tray could not start")
        .run(|_app, event| {
            // No window is the normal state: only Quit (an explicit exit code) ends the tray.
            if let tauri::RunEvent::ExitRequested { api, code: None, .. } = event {
                api.prevent_exit();
            }
        });
}

/// Development only: with `DMW_TRAY_TRACE=<file>`, states and links are appended there, so a
/// test can check them without looking at the screen. Pairing codes are never written.
pub fn trace(line: &str) {
    if let Some(file) = std::env::var_os("DMW_TRAY_TRACE") {
        use std::io::Write;
        if let Ok(mut file) = std::fs::OpenOptions::new().create(true).append(true).open(file) {
            let _ = writeln!(file, "{line}");
        }
    }
}

/// Development only: opens the tray menu over a plain white window at a fixed place, so a
/// screenshot shows the menu and nothing else of the desktop.
fn show_menu_for_screenshot(app: &tauri::AppHandle) {
    let app = app.clone();
    std::thread::spawn(move || {
        std::thread::sleep(std::time::Duration::from_secs(3));
        let on_main = app.clone();
        let _ = app.run_on_main_thread(move || {
            let window = tauri::WebviewWindowBuilder::new(&on_main, "screenshot", tauri::WebviewUrl::App("index.html".into()))
                .title("DMW Connector menu")
                .inner_size(420.0, 460.0)
                .position(100.0, 100.0)
                .decorations(false)
                .always_on_top(true)
                .build();
            if let (Ok(window), Some(menu)) = (window, on_main.try_state::<tray::TrayMenu>()) {
                let _ = window.popup_menu_at(&menu.menu, tauri::LogicalPosition::new(6.0, 6.0));
            }
        });
    });
}
