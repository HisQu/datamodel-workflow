// DMW Connector tray (F50): a thin launcher around the single-executable connector (F47),
// ADR-0036 (accepted by Johannes, 2026-10-27).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod agent_offer;
mod connector;
mod links;
mod settings;
mod status;
mod tray;
mod tray_state;
mod update_state;
mod updates;

use tauri_plugin_deep_link::DeepLinkExt;
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};

fn main() {
    let mut builder = tauri::Builder::default()
        // First: a second start, or a link on Windows and Linux, reaches the running tray.
        .plugin(tauri_plugin_single_instance::init(|_app, _argv, _cwd| {}))
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, Some(vec!["--autostarted"])));
    if let Some(updater) = updates::plugin() {
        builder = builder.plugin(updater);
    }
    builder
        .manage(connector::Connector::new())
        .manage(updates::Updates::new())
        .setup(|app| {
            // A tray app: no Dock icon on macOS.
            #[cfg(target_os = "macos")]
            app.set_activation_policy(tauri::ActivationPolicy::Accessory);
            let handle = app.handle().clone();
            tray::start_at_sign_in_on_first_run(&handle);
            tray::create(&handle)?;
            connector::start(&handle);
            updates::start_checking(&handle);
            let on_link = handle.clone();
            app.deep_link().on_open_url(move |event| {
                for link in event.urls() {
                    open_link(&on_link, &link);
                }
            });
            if let Ok(Some(started_with)) = app.deep_link().get_current() {
                for link in started_with {
                    open_link(&handle, &link);
                }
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

fn open_link(app: &tauri::AppHandle, link: &url::Url) {
    match links::parse(link) {
        Some(links::Link::Page { section }) => {
            trace(&format!("page link: {section}"));
            connector::open_page(app, section);
        }
        Some(links::Link::Pair { server_origin }) => {
            trace(&format!("pairing link for {server_origin}"));
            // Any web page can open this link: the person confirms the server first.
            let app = app.clone();
            app.dialog()
                .message(format!("Connect this PC to {server_origin}?\n\nDMW turns from that server will run on this PC with your agents. Your browser opens to approve it."))
                .title("Connect this PC to DMW")
                .buttons(MessageDialogButtons::OkCancelCustom("Connect".into(), "Cancel".into()))
                .show(move |confirmed| {
                    if confirmed {
                        connector::pair(&app, server_origin);
                    }
                });
        }
        None => {
            trace("refused link");
            tray::notify(app, "DMW Connector", "This link is not a DMW Connector link; nothing was done.");
        }
    }
}

/// Development only: with `DMW_TRAY_TRACE=<file>`, states and links are appended there, so a
/// test can check them without looking at the screen. Nothing secret is written.
pub fn trace(line: &str) {
    if let Some(file) = std::env::var_os("DMW_TRAY_TRACE") {
        use std::io::Write;
        if let Ok(mut file) = std::fs::OpenOptions::new().create(true).append(true).open(file) {
            let _ = writeln!(file, "{line}");
        }
    }
}
