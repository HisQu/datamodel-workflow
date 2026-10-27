//! The connector as the tray's sidecar: `dmw-connector run --tray`, its status on stdout and
//! the tray's requests on stdin (connector/src/cli/trayChannel.ts). The tray decides nothing
//! about turns, tools, agents or pairing; it shows what the connector reports and forwards
//! what the person asks for.

use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::Duration;

use tauri::async_runtime::Receiver;
use tauri::{AppHandle, Manager};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

use crate::status::{parse_line, ConnectorLine};
use crate::tray_state::{TrayEvent, TrayState};

/// The product's identity; any other is a test build (plan CI-7.1).
pub const PRODUCT_IDENTIFIER: &str = "de.hisqu.dmw.connector";
const GRACEFUL_STOP: Duration = Duration::from_secs(10);

pub struct Connector {
    child: Mutex<Option<CommandChild>>,
    state: Mutex<TrayState>,
    /// Which process the events belong to: a restarted connector's old events change nothing.
    generation: AtomicU64,
    /// The words last notified, so a state that stays does not notify again.
    notified: Mutex<Option<String>>,
}

impl Connector {
    pub fn new() -> Self {
        Self { child: Mutex::new(None), state: Mutex::new(TrayState::Starting), generation: AtomicU64::new(0), notified: Mutex::new(None) }
    }

    pub fn state(&self) -> TrayState {
        self.state.lock().unwrap().clone()
    }

    fn is_running(&self) -> bool {
        self.child.lock().unwrap().is_some()
    }
}

/// Moves the state machine, then shows the result and notifies when the person must act.
fn apply(app: &AppHandle, event: TrayEvent) {
    let connector = app.state::<Connector>();
    let next = {
        let mut state = connector.state.lock().unwrap();
        *state = state.next(event);
        state.clone()
    };
    crate::trace(&format!("state: {}", next.words().0));
    crate::updates::on_tray_state(app, &next);
    crate::tray::show(app, &next);
    let (label, detail) = next.words();
    let mut notified = connector.notified.lock().unwrap();
    if !next.notifies() {
        *notified = None;
    } else if notified.as_deref() != Some(label.as_str()) {
        crate::tray::notify(app, &label, detail.as_deref().unwrap_or(""));
        *notified = Some(label);
    }
}

/// The connector's arguments for this build: none for the product, which uses the connector's
/// own configuration. A test build runs only with a test configuration and data folder, never
/// the person's own (an early build did, on 27 Oct).
fn identity_arguments(app: &AppHandle) -> Result<Vec<String>, String> {
    test_build_arguments(&app.config().identifier, std::env::var("DMW_TRAY_CONNECTOR_CONFIG").ok(), std::env::var_os("DMW_CONNECTOR_DATA_DIRECTORY").is_some())
}

fn test_build_arguments(identifier: &str, config: Option<String>, has_data_folder: bool) -> Result<Vec<String>, String> {
    if identifier == PRODUCT_IDENTIFIER {
        return Ok(vec![]);
    }
    match config {
        Some(config) if has_data_folder => Ok(vec!["--config".into(), config]),
        _ => Err("This test build runs the connector only with DMW_TRAY_CONNECTOR_CONFIG and DMW_CONNECTOR_DATA_DIRECTORY set.".into()),
    }
}

fn spawn(app: &AppHandle, arguments: Vec<String>) -> Result<(Receiver<CommandEvent>, CommandChild), String> {
    let mut arguments = arguments;
    arguments.extend(identity_arguments(app)?);
    app.shell().sidecar("dmw-connector").map_err(|error| error.to_string())?.args(arguments).spawn().map_err(|error| error.to_string())
}

/// Starts `run --tray` and follows its channel until it ends.
pub fn start(app: &AppHandle) {
    let connector = app.state::<Connector>();
    if connector.is_running() {
        return;
    }
    let (mut events, child) = match spawn(app, vec!["run".into(), "--tray".into()]) {
        Ok(spawned) => spawned,
        Err(reason) => return apply(app, TrayEvent::SpawnFailed(reason)),
    };
    let generation = connector.generation.fetch_add(1, Ordering::SeqCst) + 1;
    *connector.child.lock().unwrap() = Some(child);
    apply(app, TrayEvent::Spawned);

    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let mut last_error: Option<String> = None;
        while let Some(event) = events.recv().await {
            let connector = app.state::<Connector>();
            if connector.generation.load(Ordering::SeqCst) != generation {
                continue;
            }
            match event {
                CommandEvent::Stdout(line) => match parse_line(&String::from_utf8_lossy(&line)) {
                    Some(ConnectorLine::Status { status }) => apply(&app, TrayEvent::Reported(status)),
                    Some(ConnectorLine::Reply { request, outcome }) => on_reply(&app, &request, &outcome),
                    None => {}
                },
                CommandEvent::Stderr(line) => {
                    let line = String::from_utf8_lossy(&line).trim().to_string();
                    if !line.is_empty() {
                        last_error = Some(line);
                    }
                }
                CommandEvent::Terminated(payload) => {
                    connector.child.lock().unwrap().take();
                    apply(&app, TrayEvent::Exited { code: payload.code, last_error: last_error.take() });
                }
                _ => {}
            }
        }
    });
}

/// Sends one request line to the running connector; whether one runs.
fn send(app: &AppHandle, request: &str) -> bool {
    let connector = app.state::<Connector>();
    let mut child = connector.child.lock().unwrap();
    match child.as_mut() {
        Some(child) => child.write(format!("{request}\n").as_bytes()).is_ok(),
        None => false,
    }
}

/// Asks the connector to stop, which also ends its agents' processes; after a while it is
/// ended. Then `then` runs.
pub fn stop_then(app: &AppHandle, then: impl FnOnce(&AppHandle) + Send + 'static) {
    let asked = send(app, r#"{"request":"stop"}"#);
    let app = app.clone();
    std::thread::spawn(move || {
        let connector = app.state::<Connector>();
        let step = Duration::from_millis(100);
        let mut waited = Duration::ZERO;
        while asked && connector.is_running() && waited < GRACEFUL_STOP {
            std::thread::sleep(step);
            waited += step;
        }
        if let Some(child) = connector.child.lock().unwrap().take() {
            let _ = child.kill();
        }
        then(&app);
    });
}

/// Before an update: the connector takes no new turn, finishes the running ones and stops; it
/// alone knows when that is. Then `then` runs. Nothing is killed: a turn may take a while.
pub fn stop_when_idle_then(app: &AppHandle, then: impl FnOnce(&AppHandle) + Send + 'static) {
    let asked = send(app, r#"{"request":"stop_when_idle"}"#);
    let app = app.clone();
    std::thread::spawn(move || {
        let connector = app.state::<Connector>();
        while asked && connector.is_running() {
            std::thread::sleep(Duration::from_millis(250));
        }
        then(&app);
    });
}

/// "Pause", or "Start the connector" when it is paused or stopped.
pub fn toggle_pause(app: &AppHandle) {
    if matches!(app.state::<Connector>().state(), TrayState::Paused | TrayState::Stopped { .. }) {
        start(app);
    } else {
        apply(app, TrayEvent::PauseRequested);
        stop_then(app, |_| {});
    }
}

/// "Check again" (O-3): the connector looks for the agent programs again.
pub fn check_agents(app: &AppHandle) {
    if !send(app, r#"{"request":"check_agents"}"#) {
        crate::tray::notify(app, "DMW Connector", "The connector isn't running. Choose Resume first.");
    }
}

/// The PC's own page, signed in, at `section` (plan CI-4.8): only the connector can make the link.
pub fn open_page(app: &AppHandle, section: &str) {
    let request = serde_json::json!({ "request": "open_page", "section": section }).to_string();
    if !send(app, &request) {
        crate::tray::notify(app, "DMW Connector", "The connector isn't running, so this PC's page can't open. Choose Resume first.");
    }
}

fn on_reply(app: &AppHandle, request: &str, outcome: &str) {
    let message = match (request, outcome) {
        (_, "opened" | "started" | "too_soon") => return,
        (_, "browser_never") => "Your connector settings keep the browser closed (open_browser = \"never\").",
        (_, "no_page") => "This PC's page is turned off in the connector's settings.",
        (_, "not_running") => "The connector is still starting. Try again in a moment.",
        _ => "The connector did not understand that request.",
    };
    crate::tray::notify(app, "DMW Connector", message);
}

/// After the person confirmed: stops the connector, runs its `pair <origin>` (which opens the
/// approval page in the browser and records the server itself), then starts it again.
pub fn pair(app: &AppHandle, server_origin: String) {
    apply(app, TrayEvent::PairingStarted { server: server_origin.clone() });
    stop_then(app, move |app| {
        let (mut events, child) = match spawn(app, vec!["pair".into(), server_origin.clone()]) {
            Ok(spawned) => spawned,
            Err(reason) => {
                crate::tray::notify(app, "This PC was not connected", &reason);
                return start(app);
            }
        };
        let app = app.clone();
        tauri::async_runtime::spawn(async move {
            let _child = child;
            let mut last_line: Option<String> = None;
            while let Some(event) = events.recv().await {
                match event {
                    CommandEvent::Stdout(line) | CommandEvent::Stderr(line) => {
                        let line = String::from_utf8_lossy(&line).trim().to_string();
                        if !line.is_empty() {
                            last_line = Some(line);
                        }
                    }
                    CommandEvent::Terminated(payload) => {
                        if payload.code == Some(0) {
                            crate::tray::notify(&app, "This PC is connected", &format!("DMW turns from {server_origin} can now run here."));
                        } else {
                            crate::tray::notify(&app, "This PC was not connected", last_line.as_deref().unwrap_or("The pairing did not finish."));
                        }
                        apply(&app, TrayEvent::PairingEnded);
                        start(&app);
                        return;
                    }
                    _ => {}
                }
            }
        });
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_test_build_never_runs_with_the_persons_own_configuration() {
        assert_eq!(test_build_arguments(PRODUCT_IDENTIFIER, None, false), Ok(vec![]));
        assert!(test_build_arguments("de.hisqu.dmw.connector.test", None, true).is_err());
        assert!(test_build_arguments("de.hisqu.dmw.connector.test", Some("t.toml".into()), false).is_err());
        assert_eq!(test_build_arguments("de.hisqu.dmw.connector.test", Some("t.toml".into()), true), Ok(vec!["--config".into(), "t.toml".into()]));
    }
}
