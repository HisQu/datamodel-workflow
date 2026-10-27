//! The connector as a sidecar: the tray starts `dmw-connector run`, watches it, and stops it.
//! The tray never decides anything about turns, tools or pairing; it only shows the state the
//! connector reports. Until the connector has a local status interface (plan CI-4), the state
//! comes from the process itself: started, "Connecting to …" on stdout, or its exit code.

use std::sync::Mutex;

use tauri::{AppHandle, Manager};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

/// What the tray shows. The colours follow F50: connected, working, offline, needs attention.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ConnectorState {
    Starting,
    Connected { server: String },
    NeedsAttention { reason: String },
    Offline { reason: String },
    Paused,
}

/// Everything that moves the state; `next` is the one place that decides the move.
pub enum ConnectorEvent {
    Spawned,
    SpawnFailed(String),
    Connecting { server: String },
    Exited { code: Option<i32>, last_error: Option<String> },
    PauseRequested,
}

impl ConnectorState {
    pub fn next(&self, event: ConnectorEvent) -> ConnectorState {
        match (self, event) {
            (_, ConnectorEvent::PauseRequested) => ConnectorState::Paused,
            // A paused connector was stopped on purpose: its exit changes nothing.
            (ConnectorState::Paused, ConnectorEvent::Exited { .. }) => ConnectorState::Paused,
            (_, ConnectorEvent::Spawned) => ConnectorState::Starting,
            (_, ConnectorEvent::SpawnFailed(reason)) => ConnectorState::Offline { reason },
            (_, ConnectorEvent::Connecting { server }) => ConnectorState::Connected { server },
            // Exit code 2 is the connector's "a person can act on this" (src/cli/main.ts).
            (_, ConnectorEvent::Exited { code: Some(2), last_error }) => ConnectorState::NeedsAttention {
                reason: last_error.unwrap_or_else(|| "The connector stopped and needs a setting changed.".into()),
            },
            (_, ConnectorEvent::Exited { code, last_error }) => ConnectorState::Offline {
                reason: last_error.unwrap_or_else(|| format!("The connector stopped (exit code {}).", code.map_or("none".into(), |c| c.to_string()))),
            },
        }
    }

    pub fn label(&self) -> String {
        match self {
            ConnectorState::Starting => "Starting…".into(),
            ConnectorState::Connected { server } => format!("Connected to {server}"),
            ConnectorState::NeedsAttention { reason } => format!("Needs attention: {reason}"),
            ConnectorState::Offline { reason } => format!("Offline: {reason}"),
            ConnectorState::Paused => "Paused".into(),
        }
    }

    /// The tray icon (icons/generate_tray_icons.py). "working" has an icon but no state yet:
    /// only the connector's status interface knows that a turn runs (plan CI-4).
    pub fn icon_name(&self) -> &'static str {
        match self {
            ConnectorState::Starting => "starting",
            ConnectorState::Connected { .. } => "ready",
            ConnectorState::NeedsAttention { .. } => "attention",
            ConnectorState::Offline { .. } => "offline",
            ConnectorState::Paused => "paused",
        }
    }
}

pub struct ConnectorProcess {
    child: Mutex<Option<CommandChild>>,
    state: Mutex<ConnectorState>,
}

impl ConnectorProcess {
    pub fn new() -> Self {
        Self { child: Mutex::new(None), state: Mutex::new(ConnectorState::Starting) }
    }

    pub fn state(&self) -> ConnectorState {
        self.state.lock().unwrap().clone()
    }
}

fn apply(app: &AppHandle, event: ConnectorEvent) {
    let process = app.state::<ConnectorProcess>();
    let next = {
        let mut state = process.state.lock().unwrap();
        *state = state.next(event);
        state.clone()
    };
    crate::tray::show_state(app, &next);
}

/// Proof-of-concept guard: the tray starts the connector only with a configuration a test
/// names in `DMW_TRAY_CONNECTOR_CONFIG`, never with the person's default `connector.toml`
/// (an early build did, on 27 Oct). The product drops this guard once pairing from a link
/// writes the connector's own configuration (plan CI-3).
fn run_arguments() -> Option<Vec<String>> {
    let config = std::env::var("DMW_TRAY_CONNECTOR_CONFIG").ok()?;
    Some(vec!["run".to_string(), "--config".to_string(), config])
}

pub fn start(app: &AppHandle) {
    let Some(arguments) = run_arguments() else {
        return apply(app, ConnectorEvent::Exited {
            code: Some(2),
            last_error: Some("Not started: this test build runs the connector only with a test configuration.".into()),
        });
    };
    let command = match app.shell().sidecar("dmw-connector") {
        Ok(command) => command.args(arguments),
        Err(error) => return apply(app, ConnectorEvent::SpawnFailed(error.to_string())),
    };
    let (mut events, child) = match command.spawn() {
        Ok(spawned) => spawned,
        Err(error) => return apply(app, ConnectorEvent::SpawnFailed(error.to_string())),
    };
    *app.state::<ConnectorProcess>().child.lock().unwrap() = Some(child);
    apply(app, ConnectorEvent::Spawned);

    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let mut last_error: Option<String> = None;
        while let Some(event) = events.recv().await {
            match event {
                CommandEvent::Stdout(line) => {
                    let line = String::from_utf8_lossy(&line);
                    if let Some(rest) = line.trim().strip_prefix("Connecting to ") {
                        let server = rest.split(" as ").next().unwrap_or(rest).to_string();
                        apply(&app, ConnectorEvent::Connecting { server });
                    }
                }
                CommandEvent::Stderr(line) => {
                    let line = String::from_utf8_lossy(&line).trim().to_string();
                    if !line.is_empty() {
                        last_error = Some(line);
                    }
                }
                CommandEvent::Terminated(payload) => {
                    app.state::<ConnectorProcess>().child.lock().unwrap().take();
                    apply(&app, ConnectorEvent::Exited { code: payload.code, last_error: last_error.take() });
                }
                _ => {}
            }
        }
    });
}

/// Stops the connector. Today this kills the process; the connector must offer a graceful
/// stop that also ends its agent processes (plan CI-4).
pub fn stop(app: &AppHandle) {
    if let Some(child) = app.state::<ConnectorProcess>().child.lock().unwrap().take() {
        let _ = child.kill();
    }
}

pub fn toggle_pause(app: &AppHandle) {
    if app.state::<ConnectorProcess>().state() == ConnectorState::Paused {
        start(app);
    } else {
        apply(app, ConnectorEvent::PauseRequested);
        stop(app);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_exit_while_paused_keeps_it_paused() {
        let paused = ConnectorState::Starting.next(ConnectorEvent::PauseRequested);
        assert_eq!(paused.next(ConnectorEvent::Exited { code: Some(1), last_error: None }), ConnectorState::Paused);
    }

    #[test]
    fn exit_code_two_needs_attention_and_others_are_offline() {
        let running = ConnectorState::Connected { server: "https://dmw.example.invalid".into() };
        let not_paired = running.next(ConnectorEvent::Exited { code: Some(2), last_error: Some("This PC is not paired.".into()) });
        assert_eq!(not_paired, ConnectorState::NeedsAttention { reason: "This PC is not paired.".into() });
        assert!(matches!(running.next(ConnectorEvent::Exited { code: Some(70), last_error: None }), ConnectorState::Offline { .. }));
    }
}
