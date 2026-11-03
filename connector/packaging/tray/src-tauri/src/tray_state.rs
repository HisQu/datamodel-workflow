//! The tray's one state machine (F50): what the connector process is doing, and the icon and
//! words that follow from it. Pure, so every move is tested; `connector.rs` feeds it events.

use crate::status::{ConnectorStatus, Level, Summary};

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum TrayState {
    /// Started; no status yet.
    Starting,
    /// Running, as the connector reports itself.
    Running(ConnectorStatus),
    /// Not running. `summary` says why; `last` is the connector's last report, if any.
    Stopped { summary: Summary, last: Option<ConnectorStatus> },
    /// Stopped from the menu; Resume, or starting DMW Connector again (F153), starts it again.
    Paused,
    /// Pairing with a server from a `dmw-connector://pair` link.
    Pairing { server: String },
}

pub enum TrayEvent {
    Spawned,
    SpawnFailed(String),
    Reported(ConnectorStatus),
    Exited { code: Option<i32>, last_error: Option<String> },
    PauseRequested,
    PairingStarted { server: String },
    PairingEnded,
}

/// The four colours of Johannes's brief: green ready, amber needs you, red error, grey off.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TrayIcon {
    Ready,
    NeedsYou,
    Error,
    Off,
}

impl TrayState {
    pub fn next(&self, event: TrayEvent) -> TrayState {
        match (self, event) {
            (_, TrayEvent::PauseRequested) => TrayState::Paused,
            (_, TrayEvent::PairingStarted { server }) => TrayState::Pairing { server },
            (_, TrayEvent::PairingEnded) => TrayState::Starting,
            // A paused connector, or one stopped for pairing, was stopped on purpose.
            (TrayState::Paused, TrayEvent::Exited { .. }) => TrayState::Paused,
            (TrayState::Pairing { server }, TrayEvent::Exited { .. }) => TrayState::Pairing { server: server.clone() },
            (_, TrayEvent::Spawned) => TrayState::Starting,
            (_, TrayEvent::SpawnFailed(reason)) => TrayState::Stopped {
                summary: Summary { level: Level::Error, label: "The connector could not start".into(), detail: Some(reason), action: None },
                last: None,
            },
            (_, TrayEvent::Reported(status)) => TrayState::Running(status),
            (previous, TrayEvent::Exited { code, last_error }) => {
                let last = match previous {
                    TrayState::Running(status) => Some(status.clone()),
                    _ => None,
                };
                // The connector says why it stops in its last report; the tray keeps its words.
                if let Some(status) = last.as_ref().filter(|status| status.summary.level != Level::Ready && status.summary.level != Level::Starting) {
                    return TrayState::Stopped { summary: status.summary.clone(), last };
                }
                let summary = match code {
                    Some(0) => Summary { level: Level::Starting, label: "Stopped".into(), detail: None, action: None },
                    _ => Summary {
                        level: Level::Error,
                        action: None,
                        label: "The connector stopped unexpectedly".into(),
                        detail: Some(last_error.unwrap_or_else(|| format!("Exit code {}.", code.map_or("none".into(), |code| code.to_string())))),
                    },
                };
                TrayState::Stopped { summary, last }
            }
        }
    }

    pub fn icon(&self) -> TrayIcon {
        match self {
            TrayState::Running(status) => icon_of(status.summary.level),
            // A connector that is not running is never green.
            TrayState::Stopped { summary, .. } if summary.level == Level::Ready => TrayIcon::Off,
            TrayState::Stopped { summary, .. } => icon_of(summary.level),
            TrayState::Starting | TrayState::Paused | TrayState::Pairing { .. } => TrayIcon::Off,
        }
    }

    /// The menu's first line and the line under it.
    pub fn words(&self) -> (String, Option<String>) {
        match self {
            TrayState::Starting => ("Starting…".into(), None),
            TrayState::Running(status) => (status.summary.label.clone(), status.summary.detail.clone()),
            TrayState::Stopped { summary, .. } => (summary.label.clone(), summary.detail.clone()),
            TrayState::Paused => ("Paused".into(), Some("DMW turns don't run on this PC until you resume.".into())),
            TrayState::Pairing { server } => (format!("Connecting this PC to {server}…"), Some("Approve it in your browser.".into())),
        }
    }

    /// The connector's last report, while it runs or after it stopped.
    pub fn status(&self) -> Option<&ConnectorStatus> {
        match self {
            TrayState::Running(status) => Some(status),
            TrayState::Stopped { last, .. } => last.as_ref(),
            _ => None,
        }
    }

    /// Whether this state is worth a notification: the person has to act, or it broke.
    pub fn notifies(&self) -> bool {
        matches!(self.icon(), TrayIcon::NeedsYou | TrayIcon::Error)
    }

    /// Whether starting DMW Connector again while the tray runs (from the Start menu, F153) runs
    /// the connector: it was stopped or paused. One that runs, starts or pairs stays as it is.
    pub fn runs_on_another_start(&self) -> bool {
        matches!(self, TrayState::Paused | TrayState::Stopped { .. })
    }
}

fn icon_of(level: Level) -> TrayIcon {
    match level {
        Level::Ready => TrayIcon::Ready,
        Level::NeedsYou => TrayIcon::NeedsYou,
        Level::Error => TrayIcon::Error,
        Level::Starting => TrayIcon::Off,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn status(level: Level, label: &str) -> ConnectorStatus {
        ConnectorStatus {
            summary: Summary { level, label: label.into(), detail: None, action: None },
            server: Some("https://dmw.example.invalid".into()),
            turns_running: 0,
            approvals_waiting: 0,
            agents: vec![],
            log_folder: "logs".into(),
        }
    }

    #[test]
    fn the_icon_follows_the_connectors_own_level() {
        assert_eq!(TrayState::Starting.icon(), TrayIcon::Off);
        assert_eq!(TrayState::Running(status(Level::Starting, "Connecting…")).icon(), TrayIcon::Off);
        assert_eq!(TrayState::Running(status(Level::Ready, "Connected")).icon(), TrayIcon::Ready);
        assert_eq!(TrayState::Running(status(Level::NeedsYou, "A tool waits")).icon(), TrayIcon::NeedsYou);
        assert_eq!(TrayState::Running(status(Level::Error, "Can't reach")).icon(), TrayIcon::Error);
        assert_eq!(TrayState::Paused.icon(), TrayIcon::Off);
    }

    #[test]
    fn an_exit_keeps_the_connectors_last_words_or_says_it_broke() {
        let not_connected = TrayState::Running(status(Level::NeedsYou, "Not connected to DMW yet"));
        let stopped = not_connected.next(TrayEvent::Exited { code: Some(2), last_error: None });
        assert_eq!(stopped.words().0, "Not connected to DMW yet");
        assert_eq!(stopped.icon(), TrayIcon::NeedsYou);

        let crashed = TrayState::Running(status(Level::Ready, "Connected")).next(TrayEvent::Exited { code: Some(70), last_error: Some("boom".into()) });
        assert_eq!(crashed.icon(), TrayIcon::Error);
        assert_eq!(crashed.words(), ("The connector stopped unexpectedly".into(), Some("boom".into())));
    }

    #[test]
    fn a_stop_on_purpose_stays_paused_or_pairing() {
        let paused = TrayState::Starting.next(TrayEvent::PauseRequested);
        assert_eq!(paused.next(TrayEvent::Exited { code: Some(0), last_error: None }), TrayState::Paused);
        let pairing = TrayState::Starting.next(TrayEvent::PairingStarted { server: "https://dmw.example.invalid".into() });
        assert!(matches!(pairing.next(TrayEvent::Exited { code: Some(0), last_error: None }), TrayState::Pairing { .. }));
    }

    /// F153: while the connector isn't connected, the Connectors page says to start DMW Connector
    /// from the Start menu, so that start must run it also when the tray already runs.
    #[test]
    fn another_start_runs_a_stopped_or_paused_connector_only() {
        let stopped = TrayState::Running(status(Level::NeedsYou, "Not connected to DMW yet")).next(TrayEvent::Exited { code: Some(2), last_error: None });
        assert!(stopped.runs_on_another_start());
        assert!(TrayState::Paused.runs_on_another_start());
        assert!(!TrayState::Running(status(Level::Ready, "Connected")).runs_on_another_start());
        assert!(!TrayState::Starting.runs_on_another_start());
        assert!(!TrayState::Pairing { server: "https://dmw.example.invalid".into() }.runs_on_another_start());
    }

    #[test]
    fn only_needing_the_person_or_an_error_notifies() {
        assert!(TrayState::Running(status(Level::NeedsYou, "A tool waits")).notifies());
        assert!(!TrayState::Running(status(Level::Ready, "Connected")).notifies());
        assert!(!TrayState::Paused.notifies());
    }
}
