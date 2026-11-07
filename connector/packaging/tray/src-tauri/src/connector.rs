//! The connector as the tray's sidecar: `dmw-connector run --tray`, its status on stdout and
//! the tray's requests on stdin (connector/src/cli/trayChannel.ts). The tray decides nothing
//! about turns, tools, agents or pairing; it shows what the connector reports and forwards
//! what the person asks for.

use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use tauri::async_runtime::Receiver;
use tauri::{AppHandle, Manager};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};
use tauri_plugin_shell::process::{Command, CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

use crate::agent_offer;
use crate::status::{parse_line, ConnectorLine};
use crate::tray_state::{TrayEvent, TrayState};

/// The product's identity; any other is a test build (plan CI-7.1).
pub const PRODUCT_IDENTIFIER: &str = "de.hisqu.dmw.connector";
const GRACEFUL_STOP: Duration = Duration::from_secs(10);
/// The offer asks the registry for each download's size, itself within 15 s.
const OFFER_DEADLINE: Duration = Duration::from_secs(30);
/// One request to the server, within the connector's own HTTP timeout.
const LOOK_UP_DEADLINE: Duration = Duration::from_secs(30);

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

fn command(app: &AppHandle, arguments: Vec<String>) -> Result<Command, String> {
    let mut arguments = arguments;
    arguments.extend(identity_arguments(app)?);
    Ok(app.shell().sidecar("dmw-connector").map_err(|error| error.to_string())?.args(arguments))
}

fn spawn(app: &AppHandle, arguments: Vec<String>) -> Result<(Receiver<CommandEvent>, CommandChild), String> {
    command(app, arguments)?.spawn().map_err(|error| error.to_string())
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
                    Some(ConnectorLine::Reply { outcome, .. }) => on_reply(&app, &outcome),
                    Some(ConnectorLine::InstallUpdate) => crate::updates::choose_install(&app),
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

/// DMW Connector started again while the tray runs, from the Start menu (F153): a stopped or paused
/// connector starts. A start that carries a link is the deep-link plugin's, never this.
pub fn on_another_start(app: &AppHandle, arguments: &[String]) {
    let carries_link = arguments.iter().skip(1).any(|argument| argument.contains("://"));
    if !carries_link && app.state::<Connector>().state().runs_on_another_start() {
        start(app);
    }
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

const NO_BROWSER: &str = "No browser could be opened on this PC. To sign in to its page, run `dmw-connector tools page` in a terminal and open the link it prints.";
const UNKNOWN_REQUEST: &str = "The connector did not understand that request.";

fn on_reply(app: &AppHandle, outcome: &str) {
    if let Some(message) = reply_message(outcome) {
        crate::tray::notify(app, "DMW Connector", message);
    }
}

/// What the person is told about the connector's reply to a request; `None` when nothing went
/// wrong. Page outcomes are the protocol's `PageOpening`, worded as the web app words them.
fn reply_message(outcome: &str) -> Option<&'static str> {
    match outcome {
        "opened" | "started" | "too_soon" => None,
        "browser_never" => Some("Your connector settings keep the browser closed (open_browser = \"never\")."),
        "no_browser" => Some(NO_BROWSER),
        "no_page" => Some("This PC's page is turned off in the connector's settings."),
        "not_running" => Some("The connector is still starting. Try again in a moment."),
        _ => Some(UNKNOWN_REQUEST),
    }
}

/// After the person confirmed: asks about each bundled agent program the connector offers to
/// download with it (`agent_offer`), stops the connector, runs its `pair <origin>` with the
/// answers and the link's ticket, if the person saw its account (which pairs at once, or else
/// opens the approval page in the browser, and records the server and the answers itself),
/// then starts it again, which downloads the programs chosen.
pub fn pair(app: &AppHandle, server_origin: String, ticket: Option<String>) {
    apply(app, TrayEvent::PairingStarted { server: server_origin.clone() });
    let app = app.clone();
    // The questions wait for the person: off the main thread.
    std::thread::spawn(move || {
        let programs = agent_offer::pair_arguments(&read_offer(&app), |question| ask_download(&app, question));
        pair_with(&app, server_origin, programs, ticket);
    });
}

/// The connector's offer, or none when it gives none in time.
fn read_offer(app: &AppHandle) -> Vec<agent_offer::OfferedAgent> {
    output_of(app, vec!["agents".into(), "offer".into()], None, OFFER_DEADLINE).map_or_else(Vec::new, |output| agent_offer::parse_offer(&output))
}

/// The email of the account a pairing link's ticket pairs with, as the server names it to the
/// connector (F122); `None` when the ticket no longer counts or no answer came in time. The
/// ticket goes on the connector's input, never in its arguments.
pub fn ticket_account(app: &AppHandle, server_origin: &str, ticket: &str) -> Option<String> {
    let arguments = vec!["pair".into(), server_origin.into(), "--ticket-stdin".into(), "--look-up".into()];
    output_of(app, arguments, Some(ticket), LOOK_UP_DEADLINE).and_then(|output| crate::links::ticket_account(&output))
}

/// What a short connector command prints, given one line of input; `None` when it could not
/// start, or did not end before `deadline` and was stopped.
fn output_of(app: &AppHandle, arguments: Vec<String>, input: Option<&str>, deadline: Duration) -> Option<String> {
    run_to_end(app, arguments, input, deadline, false, None).map(|ended| ended.stdout)
}

/// How a short connector command ended in time: its exit code, if it had one, and what it printed.
pub struct Ended {
    pub code: Option<i32>,
    pub stdout: String,
}

/// Runs a short connector command, given one line of input, until it ends; `None` when it could
/// not start, or did not end before `deadline` and was stopped. With `whole_tree` it runs in a job
/// object of its own (a process group elsewhere), so the stop at the deadline also ends the
/// processes it started. With `trace_as`, the test trace (`DMW_TRAY_TRACE`) gets each line it
/// prints with the seconds since its start, how it ended, and at the deadline the live processes of
/// its tree (C1-P6's diagnosis of the uninstall's erase).
pub fn run_to_end(app: &AppHandle, arguments: Vec<String>, input: Option<&str>, deadline: Duration, whole_tree: bool, trace_as: Option<&'static str>) -> Option<Ended> {
    let started = Instant::now();
    let (mut events, mut child) = command(app, arguments).ok()?.set_process_group(whole_tree).spawn().ok()?;
    if let Some(line) = input {
        if child.write(format!("{line}\n").as_bytes()).is_err() {
            let _ = child.kill();
            return None;
        }
    }
    let child = Arc::new(Mutex::new(Some(child)));
    let at_deadline = Arc::clone(&child);
    std::thread::spawn(move || {
        std::thread::sleep(deadline);
        if let Some(child) = at_deadline.lock().unwrap().take() {
            if let Some(name) = trace_as {
                let live = crate::process_tree::describe(&crate::process_tree::tree_of(child.pid()));
                crate::trace(&format!("{name}: still running at its {} s deadline; live: {live}", deadline.as_secs()));
            }
            let _ = child.kill();
        }
    });
    let traced = |stream: &str, line: &[u8]| {
        if let Some(name) = trace_as {
            crate::trace(&format!("{name}: +{:.1} s {stream}: {}", started.elapsed().as_secs_f64(), String::from_utf8_lossy(line).trim_end()));
        }
    };
    let mut stdout = String::new();
    let mut code = None;
    while let Some(event) = events.blocking_recv() {
        match event {
            CommandEvent::Stdout(line) => {
                traced("stdout", &line);
                stdout.push_str(&String::from_utf8_lossy(&line));
                stdout.push('\n');
            }
            CommandEvent::Stderr(line) => traced("stderr", &line),
            CommandEvent::Terminated(payload) => {
                if let Some(name) = trace_as {
                    crate::trace(&format!("{name}: +{:.1} s ended, exit code {:?}", started.elapsed().as_secs_f64(), payload.code));
                }
                code = payload.code;
                break;
            }
            _ => {}
        }
    }
    // Taken already: the deadline stopped it.
    let ended_in_time = child.lock().unwrap().take().is_some();
    ended_in_time.then_some(Ended { code, stdout })
}

/// One question of the offer; whether the person chose Download, which is the first button.
fn ask_download(app: &AppHandle, question: &str) -> bool {
    app.dialog()
        .message(question)
        .title(crate::texts::text("pairTitle"))
        .buttons(MessageDialogButtons::OkCancelCustom(crate::texts::text("download").into(), crate::texts::text("skipDownload").into()))
        .blocking_show()
}

fn pair_with(app: &AppHandle, server_origin: String, programs: Vec<String>, ticket: Option<String>) {
    stop_then(app, move |app| {
        let mut arguments = vec!["pair".to_string(), server_origin.clone()];
        arguments.extend(programs);
        if ticket.is_some() {
            arguments.push("--ticket-stdin".into());
        }
        let spawned = spawn(app, arguments).and_then(|(events, mut child)| match &ticket {
            Some(ticket) => match child.write(format!("{ticket}\n").as_bytes()) {
                Ok(()) => Ok((events, child)),
                Err(error) => {
                    let _ = child.kill();
                    Err(error.to_string())
                }
            },
            None => Ok((events, child)),
        });
        let (mut events, child) = match spawned {
            Ok(spawned) => spawned,
            Err(reason) => {
                crate::tray::notify(app, NOT_PAIRED, &reason);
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
                        let (title, body) = pairing_ended_words(payload.code, last_line.as_deref(), &server_origin);
                        crate::tray::notify(&app, title, &body);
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

const NOT_PAIRED: &str = "This PC was not paired";

/// What the person is told when `pair` ended. Paired is not connected: the connector that starts
/// again reports its connection in the menu as it is (C1-F4). A pairing that didn't finish leaves
/// the one this PC had, which that connector runs again.
fn pairing_ended_words(code: Option<i32>, last_line: Option<&str>, server_origin: &str) -> (&'static str, String) {
    if code == Some(0) {
        ("This PC is paired", format!("The connector connects to {server_origin} now."))
    } else {
        (NOT_PAIRED, last_line.unwrap_or("The pairing did not finish.").to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The connector protocol, which declares the page outcomes (`PageOpening`).
    const PROTOCOL: &str = include_str!("../../../../../schema/connector-protocol/connector-to-server.schema.json");

    #[test]
    fn every_page_outcome_the_protocol_declares_has_its_own_answer() {
        let protocol: serde_json::Value = serde_json::from_str(PROTOCOL).unwrap();
        let outcomes = protocol["$defs"]["PageOpening"]["enum"].as_array().unwrap();
        assert!(outcomes.iter().any(|outcome| outcome == "no_browser"));
        for outcome in outcomes {
            assert_ne!(reply_message(outcome.as_str().unwrap()), Some(UNKNOWN_REQUEST), "{outcome}");
        }
    }

    /// C1-F4: `pair` ending well means paired; the connector that starts again reports in the
    /// menu when it is connected. A pairing that didn't finish says why, in pair's own words.
    #[test]
    fn a_finished_pairing_says_paired_and_claims_no_connection() {
        let (title, body) = pairing_ended_words(Some(0), Some("Paired. Connector ID fictional-id."), "https://dmw.example.invalid");
        assert_eq!(title, "This PC is paired");
        for words in [title, body.as_str()] {
            assert!(!words.contains("connected") && !words.contains("can now run"), "{words}");
        }
        let (title, body) = pairing_ended_words(Some(1), Some("The pairing was denied in the browser."), "https://dmw.example.invalid");
        assert_eq!((title, body.as_str()), ("This PC was not paired", "The pairing was denied in the browser."));
        assert_eq!(pairing_ended_words(None, None, "https://dmw.example.invalid").1, "The pairing did not finish.");
    }

    #[test]
    fn a_browser_that_cannot_start_names_the_way_to_the_sign_in_link() {
        let message = reply_message("no_browser").unwrap();
        assert!(message.contains("dmw-connector tools page"));
    }

    #[test]
    fn a_test_build_never_runs_with_the_persons_own_configuration() {
        assert_eq!(test_build_arguments(PRODUCT_IDENTIFIER, None, false), Ok(vec![]));
        assert!(test_build_arguments("de.hisqu.dmw.connector.test", None, true).is_err());
        assert!(test_build_arguments("de.hisqu.dmw.connector.test", Some("t.toml".into()), false).is_err());
        assert_eq!(test_build_arguments("de.hisqu.dmw.connector.test", Some("t.toml".into()), true), Ok(vec!["--config".into(), "t.toml".into()]));
    }
}
