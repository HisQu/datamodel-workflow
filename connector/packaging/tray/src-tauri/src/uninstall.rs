//! Uninstalling with the application data on Windows (C1-I2, C1-P6). The uninstaller's hook
//! (`windows/hooks.nsh`) stops the tray and waits for its connector to end, then starts this
//! executable with `--erase-installation`. In this mode it turns off the start at sign-in, has the
//! connector erase this installation (`dmw-connector forget --installation`, the one eraser:
//! docs/components/connector.md, "As built: one Windows root and one eraser"), reads its outcome
//! and tells the person what stays and how to finish. Its exit code decides whether the uninstaller
//! goes on to remove the program: 0 only when the erase finished.
//!
//! Finished is fail-closed: a report of the agreed format whose outcome matches forget's exit code,
//! and nothing left that a second uninstall could still remove. Anything else keeps the program, so
//! uninstalling again can finish.

use std::time::Duration;

use serde::Deserialize;
use tauri::AppHandle;
use tauri_plugin_autostart::ManagerExt as _;
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind};

use crate::texts::{render, text};

/// The mode's first argument, given by the uninstaller and nothing else.
pub const ERASE_INSTALLATION: &str = "--erase-installation";
/// Silent and passive uninstalls: no question and no message, the exit code only.
const UNATTENDED: &str = "--unattended";
/// The uninstaller's wait ended with a connector program of this installation still running.
const CONNECTOR_STILL_RUNS: &str = "--connector-still-runs";
const REPORT_FORMAT: &str = "dmw-connector-erasure/1";
/// Unmeasured guess: forget signs out each DMW-only agent profile within its own deadlines first.
const ERASE_DEADLINE: Duration = Duration::from_secs(180);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Mode {
    unattended: bool,
    connector_still_runs: bool,
}

/// The erase mode, when the uninstaller started this executable for it; `Err` for any argument
/// the uninstaller doesn't give, which is never a reason to erase.
pub fn requested(arguments: &[String]) -> Option<Result<Mode, String>> {
    if arguments.get(1).map(String::as_str) != Some(ERASE_INSTALLATION) {
        return None;
    }
    let mut mode = Mode { unattended: false, connector_still_runs: false };
    for argument in &arguments[2..] {
        match argument.as_str() {
            UNATTENDED => mode.unattended = true,
            CONNECTOR_STILL_RUNS => mode.connector_still_runs = true,
            other => return Some(Err(format!("unknown argument {other}"))),
        }
    }
    Some(Ok(mode))
}

/// What the person can do about a leftover (forgetCommand.ts `Remedy`).
#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Remedy {
    Retry,
    EvenIfSignedIn,
    ByHand,
    None,
}

/// What stays after the erase (forgetCommand.ts `Leftover`). Another kind, remedy or reason for a
/// file not removed makes the report unreadable, so it can never count as finished.
#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Leftover {
    KeychainUnreachable { remedy: Remedy },
    SignOutUnconfirmed { agent_id: String, remedy: Remedy },
    SignInMayRemain { agent_id: String, remedy: Remedy },
    NotRemoved { path: String, reason: NotRemovedReason, remedy: Remedy },
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum NotRemovedReason {
    Link,
    Protected,
    UnexpectedEntry,
    InUse,
}

impl Leftover {
    fn remedy(&self) -> Remedy {
        match self {
            Self::KeychainUnreachable { remedy } | Self::SignOutUnconfirmed { remedy, .. } | Self::SignInMayRemain { remedy, .. } | Self::NotRemoved { remedy, .. } => *remedy,
        }
    }
}

/// What stays on purpose (forgetCommand.ts `Kept`). The shared configuration is only kept by an
/// installation with its own data folder, which the installed tray never is.
#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Kept {
    ApiKeys { count: u32 },
    SharedConfiguration {},
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
enum Outcome {
    Complete,
    Partial,
}

/// `forget --installation --json`'s one line (connector.md: `{"format":"dmw-connector-erasure/1",
/// scope, outcome, pairings, leftovers, kept}`).
#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
pub struct Report {
    format: String,
    scope: String,
    outcome: Outcome,
    pairings: Vec<String>,
    leftovers: Vec<Leftover>,
    kept: Vec<Kept>,
}

impl Report {
    /// How many API keys, shared by every connector of this user, the erase kept on purpose.
    fn kept_api_keys(&self) -> Option<u32> {
        self.kept.iter().find_map(|kept| match kept {
            Kept::ApiKeys { count } => Some(*count),
            Kept::SharedConfiguration {} => None,
        })
    }
}

/// The erase as the uninstaller acts on it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Erasure {
    /// Nothing a second uninstall could remove is left: the program may go.
    Finished(Report),
    /// Something stays that a second uninstall, the person's choice or their hand can remove: the
    /// program stays.
    Partial(Report),
    /// Nothing was erased: a connector program of this installation still runs, or forget refused
    /// because a connector or an agent's sign-in for DMW is in use.
    Refused,
    /// No outcome to act on: forget didn't start, end in time, or report as agreed.
    Failed,
}

impl Erasure {
    /// The uninstaller goes on only at 0.
    pub fn exit_code(&self) -> i32 {
        match self {
            Self::Finished(_) => 0,
            Self::Partial(_) => 3,
            Self::Refused => 2,
            Self::Failed => 1,
        }
    }

    fn trace_word(&self) -> &'static str {
        match self {
            Self::Finished(_) => "finished",
            Self::Partial(_) => "partial",
            Self::Refused => "refused",
            Self::Failed => "failed",
        }
    }
}

/// Judges forget's end: its exit code (`None` when it had none or didn't end in time) and what it
/// printed. Exit 0 is finished only with a complete report that leaves nothing; exit 3 only with a
/// partial one, which is finished when every leftover's remedy is `none` (a sign-in that may stay
/// in the OS keychain after the person chose to remove anyway: nothing a retry can change).
pub fn judge(exit_code: Option<i32>, output: &str) -> Erasure {
    let report = output
        .lines()
        .filter_map(|line| serde_json::from_str::<Report>(line.trim()).ok())
        .find(|report| report.format == REPORT_FORMAT && report.scope == "installation");
    match (exit_code, report) {
        (Some(0), Some(report)) if report.outcome == Outcome::Complete && report.leftovers.is_empty() => Erasure::Finished(report),
        (Some(3), Some(report)) if report.outcome == Outcome::Partial && !report.leftovers.is_empty() => {
            if report.leftovers.iter().all(|leftover| leftover.remedy() == Remedy::None) {
                Erasure::Finished(report)
            } else {
                Erasure::Partial(report)
            }
        }
        (Some(2), None) => Erasure::Refused,
        _ => Erasure::Failed,
    }
}

/// A message for the person: its title, its text, and whether it warns.
#[derive(Debug, PartialEq, Eq)]
pub struct Message {
    pub title: &'static str,
    pub body: String,
    pub warns: bool,
}

/// What the person is told after the erase; `None` when there is nothing to say.
pub fn message(erasure: &Erasure) -> Option<Message> {
    match erasure {
        Erasure::Finished(report) => {
            let mut lines = leftover_lines(report);
            if !report.pairings.is_empty() {
                lines.push(render("eraseRevoke", &[("servers", report.pairings.join(", ").as_str())]));
            }
            (!lines.is_empty()).then(|| Message { title: text("eraseRemovedTitle"), body: lines.join("\n"), warns: false })
        }
        Erasure::Partial(report) => {
            let mut lines = leftover_lines(report);
            lines.push(text("eraseProgramStays").to_string());
            Some(Message { title: text("eraseLeftTitle"), body: lines.join("\n"), warns: true })
        }
        Erasure::Refused => Some(Message { title: text("eraseLeftTitle"), body: text("eraseRefused").to_string(), warns: true }),
        Erasure::Failed => Some(Message { title: text("eraseLeftTitle"), body: [text("eraseFailed"), text("eraseProgramStays")].join("\n"), warns: true }),
    }
}

/// Each leftover with what to do about it, then what stays on purpose.
fn leftover_lines(report: &Report) -> Vec<String> {
    let leftovers = report.leftovers.iter().map(|leftover| match leftover {
        Leftover::KeychainUnreachable { .. } => text("eraseKeychainUnreachable").to_string(),
        Leftover::SignOutUnconfirmed { agent_id, .. } => render("eraseNotSignedOut", &[("agent", agent_id.as_str())]),
        Leftover::SignInMayRemain { agent_id, .. } => render("eraseSignInMayRemain", &[("agent", agent_id.as_str())]),
        Leftover::NotRemoved { path, reason, .. } => render(
            match reason {
                NotRemovedReason::InUse => "eraseInUse",
                NotRemovedReason::Link => "eraseLink",
                NotRemovedReason::Protected => "eraseProtected",
                NotRemovedReason::UnexpectedEntry => "eraseUnexpected",
            },
            &[("path", path.as_str())],
        ),
    });
    let kept = report.kept_api_keys().map(|count| render("eraseApiKeysKept", &[("count", count.to_string().as_str())]));
    leftovers.chain(kept).collect()
}

/// The agents whose sign-out wasn't confirmed, for the question whether to remove their files anyway.
fn unconfirmed_agents(erasure: &Erasure) -> Vec<&str> {
    match erasure {
        Erasure::Partial(report) => report
            .leftovers
            .iter()
            .filter_map(|leftover| match leftover {
                Leftover::SignOutUnconfirmed { agent_id, remedy: Remedy::EvenIfSignedIn } => Some(agent_id.as_str()),
                _ => None,
            })
            .collect(),
        _ => vec![],
    }
}

/// Runs the erase mode as its own small app (no tray, window, connector run, update check or
/// single-instance forwarding) and ends the process with the erase's exit code.
pub fn run(context: tauri::Context<tauri::Wry>, mode: Result<Mode, String>) -> ! {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(crate::tray::start_at_sign_in_plugin())
        .build(context)
        .expect("the DMW Connector's erase mode could not start");
    let handle = app.handle().clone();
    std::thread::spawn(move || {
        let erasure = match mode {
            Ok(mode) => erase(&handle, mode),
            Err(problem) => {
                crate::trace(&format!("erase: failed ({problem})"));
                Erasure::Failed
            }
        };
        handle.cleanup_before_exit();
        std::process::exit(erasure.exit_code());
    });
    app.run(|_, event| {
        if let tauri::RunEvent::ExitRequested { api, code: None, .. } = event {
            api.prevent_exit();
        }
    });
    unreachable!("the erase mode ends the process itself");
}

fn erase(app: &AppHandle, mode: Mode) -> Erasure {
    let erasure = if mode.connector_still_runs {
        Erasure::Refused
    } else {
        // Off before the erase: a sign-in meanwhile, or after an erase that can't finish, starts
        // nothing that writes the data again.
        turn_off_start_at_sign_in(app);
        let first = erase_once(app, false);
        // Only a person can choose to remove a profile whose sign-out wasn't confirmed.
        let remove_anyway = !mode.unattended && {
            let agents = unconfirmed_agents(&first);
            !agents.is_empty() && ask_remove_anyway(app, &agents.join(", "))
        };
        if remove_anyway {
            erase_once(app, true)
        } else {
            first
        }
    };
    crate::trace(&format!("erase: {}", erasure.trace_word()));
    if let Erasure::Finished(report) | Erasure::Partial(report) = &erasure {
        if let Some(count) = report.kept_api_keys() {
            crate::trace(&format!("erase: kept {count} API key(s)"));
        }
    }
    if !mode.unattended {
        if let Some(message) = message(&erasure) {
            show(app, &message);
        }
    }
    erasure
}

fn erase_once(app: &AppHandle, even_if_signed_in: bool) -> Erasure {
    let mut arguments: Vec<String> = vec!["forget".into(), "--installation".into(), "--yes".into(), "--json".into()];
    if even_if_signed_in {
        arguments.push("--even-if-signed-in".into());
    }
    // Its own job object: at the deadline the sign-outs it started end with it.
    match crate::connector::run_to_end(app, arguments, None, ERASE_DEADLINE, true, Some("forget")) {
        Some(ended) => judge(ended.code, &ended.stdout),
        None => Erasure::Failed,
    }
}

/// Removes the start at sign-in's `Run` value, also one Task Manager has switched off (which
/// `is_enabled` doesn't count); removing an absent one is no error.
fn turn_off_start_at_sign_in(app: &AppHandle) {
    let launcher = app.autolaunch();
    let _ = launcher.disable();
    if launcher.is_enabled().unwrap_or(true) {
        crate::trace("start at sign-in: still on");
    }
}

fn ask_remove_anyway(app: &AppHandle, agents: &str) -> bool {
    app.dialog()
        .message(render("eraseRemoveAnyway", &[("agents", agents)]))
        .title(text("eraseTitle"))
        .kind(MessageDialogKind::Warning)
        .buttons(MessageDialogButtons::OkCancelCustom(text("eraseRemoveAnywayButton").into(), text("eraseKeep").into()))
        .blocking_show()
}

fn show(app: &AppHandle, message: &Message) {
    app.dialog()
        .message(message.body.clone())
        .title(message.title)
        .kind(if message.warns { MessageDialogKind::Warning } else { MessageDialogKind::Info })
        .buttons(MessageDialogButtons::Ok)
        .blocking_show();
}

#[cfg(test)]
mod tests {
    use super::*;

    fn arguments(words: &[&str]) -> Vec<String> {
        std::iter::once("dmw-connector-tray.exe").chain(words.iter().copied()).map(String::from).collect()
    }

    const COMPLETE: &str = r#"{"format":"dmw-connector-erasure/1","scope":"installation","outcome":"complete","pairings":["https://dmw.example.invalid"],"leftovers":[],"kept":[{"kind":"api_keys","count":2}]}"#;
    const IN_USE: &str = r#"{"format":"dmw-connector-erasure/1","scope":"installation","outcome":"partial","pairings":[],"leftovers":[{"kind":"not_removed","path":"C:\\Users\\ada\\AppData\\Local\\DMW\\connector","reason":"in_use","code":"EBUSY","remedy":"retry"}],"kept":[]}"#;
    const SIGN_IN_MAY_REMAIN: &str = r#"{"format":"dmw-connector-erasure/1","scope":"installation","outcome":"partial","pairings":[],"leftovers":[{"kind":"sign_in_may_remain","agent_id":"claude-code","reason":"not_verified","remedy":"none"}],"kept":[]}"#;
    const UNCONFIRMED: &str = r#"{"format":"dmw-connector-erasure/1","scope":"installation","outcome":"partial","pairings":[],"leftovers":[{"kind":"sign_out_unconfirmed","agent_id":"claude-code","folder":"C:\\Users\\ada\\AppData\\Local\\DMW\\connector\\agent-profiles\\claude-code","reason":"not_verified","remedy":"even_if_signed_in"},{"kind":"keychain_unreachable","service":"dmw-connector-device","remedy":"retry"}],"kept":[]}"#;

    fn message_of(code: Option<i32>, output: &str) -> Message {
        message(&judge(code, output)).unwrap()
    }

    // Spec (hooks.nsh): the uninstaller starts this mode with --erase-installation first, adding
    // only --unattended and --connector-still-runs; every other start is the tray's.
    #[test]
    fn only_the_uninstallers_first_argument_selects_the_erase_mode() {
        assert_eq!(requested(&arguments(&[])), None);
        assert_eq!(requested(&arguments(&["--autostarted"])), None);
        assert_eq!(requested(&arguments(&["dmw-connector://pair?server=x", ERASE_INSTALLATION])), None);
        assert_eq!(requested(&arguments(&[ERASE_INSTALLATION])), Some(Ok(Mode { unattended: false, connector_still_runs: false })));
        assert_eq!(requested(&arguments(&[ERASE_INSTALLATION, UNATTENDED, CONNECTOR_STILL_RUNS])), Some(Ok(Mode { unattended: true, connector_still_runs: true })));
        assert!(matches!(requested(&arguments(&[ERASE_INSTALLATION, "--all"])), Some(Err(_))));
    }

    // Spec (C1-P6 I-3, lead 15:30): the program goes only when the erase is complete, or when every
    // leftover's remedy is `none`; retryable leftovers keep it.
    #[test]
    fn the_program_goes_only_after_a_complete_erase_or_when_only_none_remedies_are_left() {
        assert!(matches!(judge(Some(0), COMPLETE), Erasure::Finished(_)));
        assert!(matches!(judge(Some(3), SIGN_IN_MAY_REMAIN), Erasure::Finished(_)));
        assert!(matches!(judge(Some(3), IN_USE), Erasure::Partial(_)));
        assert!(matches!(judge(Some(3), UNCONFIRMED), Erasure::Partial(_)));
        assert_eq!(judge(Some(0), COMPLETE).exit_code(), 0);
        assert_eq!(judge(Some(3), SIGN_IN_MAY_REMAIN).exit_code(), 0);
        assert_eq!(judge(Some(3), IN_USE).exit_code(), 3);
    }

    // Spec (I-3): no other end of forget lets the uninstall go on.
    #[test]
    fn every_other_end_of_forget_keeps_the_program() {
        let other_scope = COMPLETE.replace(r#""scope":"installation""#, r#""scope":"everything""#);
        let other_format = COMPLETE.replace("dmw-connector-erasure/1", "dmw-connector-erasure/2");
        let unknown_kind = IN_USE.replace("not_removed", "left_somewhere");
        let unknown_remedy = IN_USE.replace(r#""remedy":"retry""#, r#""remedy":"wait""#);
        let complete_with_leftovers = IN_USE.replace(r#""outcome":"partial""#, r#""outcome":"complete""#);
        let partial_without_leftovers = COMPLETE.replace(r#""outcome":"complete""#, r#""outcome":"partial""#);
        for (code, output) in [
            (Some(0), ""),
            (Some(0), "Deleted. Revoke this PC in the web app as well: none."),
            (Some(0), IN_USE),
            (Some(0), complete_with_leftovers.as_str()),
            (Some(3), COMPLETE),
            (Some(3), partial_without_leftovers.as_str()),
            (Some(0), other_scope.as_str()),
            (Some(0), other_format.as_str()),
            (Some(3), unknown_kind.as_str()),
            (Some(3), unknown_remedy.as_str()),
            (Some(1), ""),
            (Some(2), COMPLETE),
            (None, COMPLETE),
            (Some(-1073741819), ""),
        ] {
            let erasure = judge(code, output);
            assert!(!matches!(erasure, Erasure::Finished(_)), "{code:?} {output}");
            assert_ne!(erasure.exit_code(), 0, "{code:?} {output}");
        }
        assert_eq!(judge(Some(2), ""), Erasure::Refused);
    }

    // Spec (I-4): a partial erase names each leftover with what to do and says the program stays;
    // an unconfirmed sign-out's agents are the ones the person is asked about.
    #[test]
    fn a_partial_erase_tells_what_stays_and_how_to_finish() {
        let erasure = judge(Some(3), UNCONFIRMED);
        let told = message(&erasure).unwrap();
        assert!(told.warns);
        assert!(told.body.contains(&render("eraseNotSignedOut", &[("agent", "claude-code")])), "{}", told.body);
        assert!(told.body.contains(text("eraseKeychainUnreachable")), "{}", told.body);
        assert!(told.body.ends_with(text("eraseProgramStays")), "{}", told.body);
        assert_eq!(unconfirmed_agents(&erasure), vec!["claude-code"]);
        assert!(unconfirmed_agents(&judge(Some(3), IN_USE)).is_empty());
        let in_use = message_of(Some(3), IN_USE);
        assert!(in_use.body.contains(&render("eraseInUse", &[("path", r"C:\Users\ada\AppData\Local\DMW\connector")])), "{}", in_use.body);
    }

    // Spec (I-4; lead, 7 Nov 15:45): after a finished erase the person learns that the pairing is
    // revoked on the server, not by the uninstall, and that the shared API keys stay in Windows
    // Credential Manager and how to delete them there: never a command of the program the uninstall
    // removes next. With nothing to say, no message.
    #[test]
    fn a_finished_erase_names_the_pairings_to_revoke_and_where_the_kept_api_keys_stay() {
        let finished = message_of(Some(0), COMPLETE);
        assert!(!finished.warns);
        assert!(finished.body.contains(&render("eraseRevoke", &[("servers", "https://dmw.example.invalid")])), "{}", finished.body);
        assert!(finished.body.contains(&render("eraseApiKeysKept", &[("count", "2")])), "{}", finished.body);
        assert!(finished.body.contains(".dmw-connector"), "{}", finished.body);
        assert!(!finished.body.contains("dmw-connector forget"), "{}", finished.body);
        let quiet = COMPLETE.replace(r#"["https://dmw.example.invalid"]"#, "[]").replace(r#"[{"kind":"api_keys","count":2}]"#, "[]");
        assert_eq!(message(&judge(Some(0), &quiet)), None);
        let may_remain = message_of(Some(3), SIGN_IN_MAY_REMAIN);
        assert!(may_remain.body.contains(&render("eraseSignInMayRemain", &[("agent", "claude-code")])), "{}", may_remain.body);
        assert!(!may_remain.body.contains(text("eraseProgramStays")), "{}", may_remain.body);
    }

    // Spec (I-4): refused and failed erases keep the program and say so.
    #[test]
    fn a_refused_or_failed_erase_says_what_to_do() {
        assert_eq!(message(&Erasure::Refused).unwrap().body, text("eraseRefused"));
        assert!(message(&Erasure::Failed).unwrap().body.contains(text("eraseProgramStays")));
    }
}
