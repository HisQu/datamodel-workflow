// DMW Connector tray (F50): a thin launcher around the single-executable connector (F47),
// ADR-0036 (accepted by Johannes, 2026-10-27).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod agent_offer;
mod connector;
mod links;
mod process_tree;
mod settings;
mod status;
mod texts;
mod tray;
mod tray_state;
mod uninstall;
mod update_state;
mod updates;

use tauri_plugin_deep_link::DeepLinkExt;
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};

fn main() {
    let context = tauri::generate_context!();
    // The uninstaller's erase mode (C1-P6) comes before the tray's builder, so a running tray's
    // single-instance plugin can never take it over.
    let arguments: Vec<String> = std::env::args_os().map(|argument| argument.to_string_lossy().into_owned()).collect();
    if let Some(mode) = uninstall::requested(&arguments) {
        uninstall::run(context, mode);
    }
    tauri::Builder::default()
        // First: a second start, or a link on Windows and Linux, reaches the running tray; a
        // second start from the Start menu runs a stopped connector (F153).
        .plugin(tauri_plugin_single_instance::init(|app, argv, _cwd| connector::on_another_start(app, &argv)))
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tray::start_at_sign_in_plugin())
        // The public key it trusts is the one in tauri.conf.json (docs/connector-release.md RE-1).
        .plugin(tauri_plugin_updater::Builder::new().build())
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
        .build(context)
        .expect("the DMW Connector tray could not start")
        .run(|_app, event| {
            // No window is the normal state: only Quit (an explicit exit code) ends the tray.
            if let tauri::RunEvent::ExitRequested { api, code: None, .. } = event {
                api.prevent_exit();
            }
        });
}

fn open_link(app: &tauri::AppHandle, link: &url::Url) {
    match links::pairing_link(link) {
        Some(pairing) => {
            trace(&format!("pairing link for {}", pairing.server_origin));
            let app = app.clone();
            // The server names the ticket's account, off the main thread; then the person decides.
            std::thread::spawn(move || {
                let account = pairing.ticket.as_deref().and_then(|ticket| connector::ticket_account(&app, &pairing.server_origin, ticket));
                // Any web page can open this link: the person confirms the server, and its account, first.
                let confirmed = app
                    .dialog()
                    .message(links::confirmation(&pairing.server_origin, account.as_deref()))
                    .title(texts::text("pairTitle"))
                    .buttons(MessageDialogButtons::OkCancelCustom(texts::text("connect").into(), texts::text("cancel").into()))
                    .blocking_show();
                if confirmed {
                    // Only a ticket whose account the person saw approves the pairing.
                    connector::pair(&app, pairing.server_origin, account.and(pairing.ticket));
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
