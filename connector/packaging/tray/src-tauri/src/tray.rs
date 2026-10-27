//! The tray icon and its menu (F50). Lines marked "stub" wait for the connector's local status
//! interface (plan CI-4); the tray shows what the connector reports and never works it out.

use tauri::image::Image;
use tauri::menu::{CheckMenuItem, Menu, MenuEvent, MenuItem, PredefinedMenuItem, Submenu};
use tauri::{AppHandle, Manager, Wry};
use tauri_plugin_autostart::ManagerExt as _;
use tauri_plugin_notification::NotificationExt as _;

use crate::connector::{self, ConnectorState};

const TRAY_ID: &str = "dmw-connector";

pub struct TrayMenu {
    pub menu: Menu<Wry>,
    status: MenuItem<Wry>,
    pause: MenuItem<Wry>,
    autostart: CheckMenuItem<Wry>,
}

fn item(app: &AppHandle, id: &str, text: &str, enabled: bool) -> tauri::Result<MenuItem<Wry>> {
    MenuItem::with_id(app, id, text, enabled, None::<&str>)
}

pub fn create(app: &AppHandle) -> tauri::Result<()> {
    let status = item(app, "status", "Starting…", false)?;
    // Stubs until CI-4: the connector reports server, account, agents and waiting approvals.
    let server = item(app, "server", "Server: shown once the connector reports it", false)?;
    let account = item(app, "account", "Account: shown once the connector reports it", false)?;
    let agents = Submenu::with_items(app, "Agents", true, &[
        &item(app, "agent-claude-code", "Claude Code: waiting for the connector", false)?,
        &item(app, "agent-codex", "Codex: waiting for the connector", false)?,
        &PredefinedMenuItem::separator(app)?,
        &item(app, "agents-set-up", "Set up an agent…", true)?,
    ])?;
    let approvals = item(app, "approvals", "No tool approvals waiting", false)?;
    let pause = item(app, "pause", "Pause", true)?;
    let autostart_enabled = app.autolaunch().is_enabled().unwrap_or(false);
    let autostart = CheckMenuItem::with_id(app, "autostart", "Start at sign-in", true, autostart_enabled, None::<&str>)?;
    let menu = Menu::with_items(app, &[
        &status,
        &PredefinedMenuItem::separator(app)?,
        &server,
        &account,
        &agents,
        &approvals,
        &PredefinedMenuItem::separator(app)?,
        &item(app, "open-dmw", "Open DMW", true)?,
        &pause,
        &autostart,
        &item(app, "logs", "Show logs", true)?,
        &PredefinedMenuItem::separator(app)?,
        &item(app, "quit", "Quit DMW Connector", true)?,
    ])?;

    let mut tray = tauri::tray::TrayIconBuilder::with_id(TRAY_ID);
    if let Some(icon) = state_icon(app, &ConnectorState::Starting) {
        tray = tray.icon(icon);
    }
    tray
        .tooltip("DMW Connector: starting")
        .menu(&menu)
        .show_menu_on_left_click(true)
        .on_menu_event(on_menu_event)
        .build(app)?;
    app.manage(TrayMenu { menu, status, pause, autostart });
    Ok(())
}

/// F47: the connector starts at sign-in unless the person turned that off. The first run
/// turns it on; from then on only the menu's "Start at sign-in" changes it.
pub fn start_at_sign_in_on_first_run(app: &AppHandle) {
    let Ok(folder) = app.path().app_config_dir() else { return };
    let marker = folder.join("start-at-sign-in-chosen");
    if marker.exists() {
        return;
    }
    if app.autolaunch().enable().is_ok() {
        let _ = std::fs::create_dir_all(&folder).and_then(|()| std::fs::write(&marker, b"on\n"));
        crate::trace("start at sign-in: turned on at first run");
    }
}

pub fn show_state(app: &AppHandle, state: &ConnectorState) {
    let label = state.label();
    crate::trace(&format!("state: {label}"));
    if let Some(tray) = app.tray_by_id(TRAY_ID) {
        let _ = tray.set_icon(state_icon(app, state));
        let _ = tray.set_tooltip(Some(format!("DMW Connector: {label}")));
    }
    if let Some(menu) = app.try_state::<TrayMenu>() {
        let _ = menu.status.set_text(&label);
        let _ = menu.pause.set_text(if *state == ConnectorState::Paused { "Resume" } else { "Pause" });
    }
    if matches!(state, ConnectorState::NeedsAttention { .. }) {
        notify(app, "DMW Connector needs attention", &label);
    }
}

pub fn notify(app: &AppHandle, title: &str, body: &str) {
    let _ = app.notification().builder().title(title).body(body).show();
}

fn on_menu_event(app: &AppHandle, event: MenuEvent) {
    match event.id().as_ref() {
        "pause" => connector::toggle_pause(app),
        "autostart" => {
            let launcher = app.autolaunch();
            let enable = !launcher.is_enabled().unwrap_or(false);
            let _ = if enable { launcher.enable() } else { launcher.disable() };
            if let Ok(folder) = app.path().app_config_dir() {
                let choice: &[u8] = if enable { b"on\n" } else { b"off\n" };
                let _ = std::fs::create_dir_all(&folder).and_then(|()| std::fs::write(folder.join("start-at-sign-in-chosen"), choice));
            }
            if let Some(menu) = app.try_state::<TrayMenu>() {
                let _ = menu.autostart.set_checked(launcher.is_enabled().unwrap_or(false));
            }
        }
        // Stubs: each needs a fact or an action the connector must offer first (plan CI-4).
        "open-dmw" => notify(app, "Open DMW", "Opens the paired server's address once the connector reports it."),
        "logs" => notify(app, "Show logs", "Opens the connector's log folder once the connector reports its path."),
        "agents-set-up" => notify(app, "Set up an agent", "Starts the connector's own agent setup (install, account, sign-in)."),
        "quit" => {
            connector::stop(app);
            app.exit(0);
        }
        _ => {}
    }
}

/// DMW's symbol with the M in the state's colour and a badge as the second cue, generated by
/// `icons/generate_tray_icons.py`. 32 px from 150 % display scaling up, else the 16 px design.
fn state_icon(app: &AppHandle, state: &ConnectorState) -> Option<Image<'static>> {
    macro_rules! sizes {
        ($name:literal) => {
            (
                include_bytes!(concat!("../icons/tray/tray-", $name, "-16.png")).as_slice(),
                include_bytes!(concat!("../icons/tray/tray-", $name, "-32.png")).as_slice(),
            )
        };
    }
    let (small, large) = match state.icon_name() {
        "ready" => sizes!("ready"),
        "attention" => sizes!("attention"),
        "offline" => sizes!("offline"),
        "paused" => sizes!("paused"),
        _ => sizes!("starting"),
    };
    let scale = app.primary_monitor().ok().flatten().map_or(1.0, |monitor| monitor.scale_factor());
    Image::from_bytes(if scale >= 1.5 { large } else { small }).ok()
}
