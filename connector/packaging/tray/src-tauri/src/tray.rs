//! The tray icon and its menu (F50). Everything shown comes from `TrayState`, and through it
//! from the connector's own report; the menu is rebuilt whenever the state changes.

use tauri::image::Image;
use tauri::menu::{CheckMenuItem, IsMenuItem, Menu, MenuEvent, MenuItem, PredefinedMenuItem, Submenu};
use tauri::{AppHandle, Wry};
use tauri_plugin_autostart::ManagerExt as _;
use tauri_plugin_notification::NotificationExt as _;
use tauri_plugin_opener::OpenerExt as _;

use crate::connector::{self, Connector};
use crate::status::Action;
use crate::tray_state::{TrayIcon, TrayState};
use crate::update_state::UpdateState;
use tauri::Manager;

const TRAY_ID: &str = "dmw-connector";
const INSTALL_PREFIX: &str = "install:";
const RECOVER_PREFIX: &str = "recover:";

pub fn create(app: &AppHandle) -> tauri::Result<()> {
    let state = TrayState::Starting;
    let mut tray = tauri::tray::TrayIconBuilder::with_id(TRAY_ID).menu(&menu(app, &state)?).show_menu_on_left_click(true).on_menu_event(on_menu_event);
    if let Some(icon) = icon(app, state.icon()) {
        tray = tray.icon(icon);
    }
    tray.tooltip("DMW Connector: starting").build(app)?;
    Ok(())
}

/// Shows a state: the icon's colour, the tooltip and the menu.
pub fn show(app: &AppHandle, state: &TrayState) {
    let Some(tray) = app.tray_by_id(TRAY_ID) else { return };
    let _ = tray.set_icon(icon(app, state.icon()));
    let _ = tray.set_tooltip(Some(format!("DMW Connector: {}", state.words().0)));
    if let Ok(menu) = menu(app, state) {
        let _ = tray.set_menu(Some(menu));
    }
}

pub fn notify(app: &AppHandle, title: &str, body: &str) {
    let _ = app.notification().builder().title(title).body(body).show();
}

fn item(app: &AppHandle, id: &str, text: &str, enabled: bool) -> tauri::Result<MenuItem<Wry>> {
    MenuItem::with_id(app, id, text, enabled, None::<&str>)
}

/// The menu's first line names the tray's own version (F160): "DMW Connector 0.1.7 · Connected".
fn first_line(version: &str, label: &str) -> String {
    format!("DMW Connector {version} · {label}")
}

fn menu(app: &AppHandle, state: &TrayState) -> tauri::Result<Menu<Wry>> {
    let (label, detail) = state.words();
    let status = state.status();
    let first = first_line(&app.package_info().version.to_string(), &label);
    let mut items: Vec<Box<dyn IsMenuItem<Wry>>> = vec![Box::new(item(app, "status", &first, false)?)];
    if let Some(detail) = detail {
        items.push(Box::new(item(app, "detail", &detail, false)?));
    }
    items.push(Box::new(PredefinedMenuItem::separator(app)?));
    if let Some(server) = status.and_then(|status| status.server.as_deref()) {
        items.push(Box::new(item(app, "server", &format!("Server: {server}"), false)?));
    }
    items.push(Box::new(agents_menu(app, state)?));
    // A waiting tool is answered in its Run in the web app (Johannes, 3 Nov 18:47: tool approval
    // "to just be an in app setting"); the page stays for changing or forgetting answers.
    items.push(Box::new(item(app, "approvals", "Tool approvals…", matches!(state, TrayState::Running(_)))?));
    items.push(Box::new(PredefinedMenuItem::separator(app)?));
    let pair_again = status.is_some_and(|status| status.summary.action == Some(Action::PairAgain));
    if pair_again {
        items.push(Box::new(item(app, "pair-again", crate::texts::text("pairAgain"), true)?));
    } else {
        items.push(Box::new(item(app, "open-dmw", "Open DMW", status.and_then(|status| status.server.as_ref()).is_some())?));
    }
    let paused = *state == TrayState::Paused;
    let stopped = matches!(state, TrayState::Stopped { .. });
    if !pair_again {
        items.push(Box::new(item(app, "pause", if paused || stopped { "Start the connector" } else { "Pause" }, !matches!(state, TrayState::Pairing { .. }))?));
    }
    let autostart = app.autolaunch().is_enabled().unwrap_or(false);
    items.push(Box::new(CheckMenuItem::with_id(app, "autostart", "Start at sign-in", true, autostart, None::<&str>)?));
    items.push(Box::new(item(app, "logs", "Show logs", status.is_some())?));
    items.push(Box::new(PredefinedMenuItem::separator(app)?));
    let update = app.state::<crate::updates::Updates>().state();
    match &update {
        UpdateState::Staged { .. } => items.push(Box::new(item(app, "update-install", &update.words(), true)?)),
        _ => items.push(Box::new(item(app, "update-state", &update.words(), false)?)),
    }
    if let Some(version) = crate::updates::recovery_offer(app) {
        items.push(Box::new(item(app, &format!("{RECOVER_PREFIX}{version}"), &format!("Go back to version {version}, the last that ran"), true)?));
    }
    items.push(Box::new(item(app, "updates", "Check for updates now", true)?));
    items.push(Box::new(PredefinedMenuItem::separator(app)?));
    items.push(Box::new(item(app, "quit", "Quit DMW Connector", true)?));
    let references: Vec<&dyn IsMenuItem<Wry>> = items.iter().map(|item| item.as_ref()).collect();
    Menu::with_items(app, &references)
}

/// One line per agent, as the connector reports it; a missing program's line opens its official
/// install page (O-3).
fn agents_menu(app: &AppHandle, state: &TrayState) -> tauri::Result<Submenu<Wry>> {
    let mut items: Vec<Box<dyn IsMenuItem<Wry>>> = vec![];
    for agent in state.status().map(|status| status.agents.as_slice()).unwrap_or_default() {
        let name = agent.title.clone().unwrap_or_else(|| agent.agent_id.clone());
        let version = agent.version.as_deref().map(|version| format!(" {version}")).unwrap_or_default();
        let text = format!("{name}{version}: {}", agent_state_text(&agent.state));
        match &agent.install_url {
            Some(_) => items.push(Box::new(item(app, &format!("{INSTALL_PREFIX}{}", agent.agent_id), &format!("{name}: not installed. Install…"), true)?)),
            None => items.push(Box::new(item(app, &format!("agent:{}", agent.agent_id), &text, false)?)),
        }
    }
    if !items.is_empty() {
        items.push(Box::new(PredefinedMenuItem::separator(app)?));
    }
    let running = matches!(state, TrayState::Running(_));
    items.push(Box::new(item(app, "agents-check", "Check again", running)?));
    items.push(Box::new(item(app, "agents-page", "Set up agents on this PC…", running)?));
    let references: Vec<&dyn IsMenuItem<Wry>> = items.iter().map(|item| item.as_ref()).collect();
    Submenu::with_items(app, "Agents", true, &references)
}

fn agent_state_text(state: &str) -> &'static str {
    match state {
        "ready" => "ready",
        "not_installed" => "not installed",
        "not_logged_in" => "sign-in needed",
        "off" => "off",
        _ => "not working",
    }
}

fn on_menu_event(app: &AppHandle, event: MenuEvent) {
    let id = event.id().as_ref();
    let status = app.state::<Connector>().state().status().cloned();
    if let Some(version) = id.strip_prefix(RECOVER_PREFIX) {
        return crate::updates::recover(app, version.to_string());
    }
    if let Some(agent_id) = id.strip_prefix(INSTALL_PREFIX) {
        let url = status.as_ref().and_then(|status| status.agents.iter().find(|agent| agent.agent_id == agent_id)).and_then(|agent| agent.install_url.clone());
        if let Some(url) = url {
            let _ = app.opener().open_url(url, None::<&str>);
        }
        return;
    }
    match id {
        "approvals" => connector::open_page(app, "approvals"),
        "agents-page" => connector::open_page(app, "agents"),
        "agents-check" => connector::check_agents(app),
        "pair-again" => {
            if let Some(server) = status.and_then(|status| status.server) {
                connector::pair(app, server, None);
            }
        }
        "open-dmw" => {
            if let Some(server) = status.and_then(|status| status.server) {
                let _ = app.opener().open_url(server, None::<&str>);
            }
        }
        "logs" => {
            if let Some(status) = status {
                let _ = app.opener().open_path(status.log_folder, None::<&str>);
            }
        }
        "pause" => connector::toggle_pause(app),
        "autostart" => {
            let launcher = app.autolaunch();
            let enable = !launcher.is_enabled().unwrap_or(false);
            let _ = if enable { launcher.enable() } else { launcher.disable() };
            crate::settings::change(app, |settings| settings.start_at_sign_in_chosen = true);
            show(app, &app.state::<Connector>().state());
        }
        "updates" => crate::updates::check_now(app),
        "update-install" => crate::updates::choose_install(app),
        "quit" => connector::stop_then(app, |app| app.exit(0)),
        _ => {}
    }
}

/// The start at sign-in (F47), set up once: the tray and the uninstaller's erase mode
/// (uninstall.rs) name the same entry.
pub fn start_at_sign_in_plugin<R: tauri::Runtime>() -> tauri::plugin::TauriPlugin<R> {
    tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, Some(vec!["--autostarted"]))
}

/// F47: the connector starts at sign-in unless the person turned that off. The first run turns
/// it on; from then on only the menu changes it.
pub fn start_at_sign_in_on_first_run(app: &AppHandle) {
    if crate::settings::load(app).start_at_sign_in_chosen {
        return;
    }
    if app.autolaunch().enable().is_ok() {
        crate::settings::change(app, |settings| settings.start_at_sign_in_chosen = true);
        crate::trace("start at sign-in: turned on at first run");
    }
}

/// DMW's logo with its M in the state's colour (`icons/generate_tray_icons.py`). The 32 px
/// design from 150 % display scaling up, else the 16 px one.
fn icon(app: &AppHandle, state: TrayIcon) -> Option<Image<'static>> {
    macro_rules! sizes {
        ($name:literal) => {
            (
                include_bytes!(concat!("../icons/tray/tray-", $name, "-16.png")).as_slice(),
                include_bytes!(concat!("../icons/tray/tray-", $name, "-32.png")).as_slice(),
            )
        };
    }
    let (small, large) = match state {
        TrayIcon::Ready => sizes!("ready"),
        TrayIcon::NeedsYou => sizes!("needs-you"),
        TrayIcon::Error => sizes!("error"),
        TrayIcon::Off => sizes!("off"),
    };
    let scale = app.primary_monitor().ok().flatten().map_or(1.0, |monitor| monitor.scale_factor());
    Image::from_bytes(if scale >= 1.5 { large } else { small }).ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// F160: "how to know which version is deployed/running?" The tray's first line says it.
    #[test]
    fn the_first_line_names_the_running_version() {
        assert_eq!(first_line("0.1.7", "Connected to https://dmw.example.invalid"), "DMW Connector 0.1.7 · Connected to https://dmw.example.invalid");
    }
}
