//! What the connector reports on its tray channel (`run --tray`, connector/src/cli/trayChannel.ts
//! and connector/src/runtime/runtimeStatus.ts). The connector decides every word and level; the
//! tray only reads them.

use serde::Deserialize;

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Level {
    Starting,
    Ready,
    NeedsYou,
    Error,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
pub struct Summary {
    pub level: Level,
    pub label: String,
    pub detail: Option<String>,
    pub action: Option<Action>,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    PairAgain,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
pub struct StatusAgent {
    pub agent_id: String,
    pub title: Option<String>,
    pub state: String,
    pub version: Option<String>,
    pub program_line: Option<String>,
    pub install_url: Option<String>,
}

/// `dmw-connector-status/1`.
#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
pub struct ConnectorStatus {
    pub summary: Summary,
    pub server: Option<String>,
    pub turns_running: u32,
    pub approvals_waiting: u32,
    pub agents: Vec<StatusAgent>,
    pub log_folder: String,
}

/// One line on the connector's stdout.
#[derive(Debug, Deserialize, PartialEq, Eq)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ConnectorLine {
    Status { status: ConnectorStatus },
    Reply { request: String, outcome: String },
    /// The person chose Update for this PC on the web app's Connectors page (F159).
    InstallUpdate,
}

/// A line that is not the channel's is ignored: the tray never guesses at text.
pub fn parse_line(line: &str) -> Option<ConnectorLine> {
    serde_json::from_str(line.trim()).ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_connectors_status_and_replies_and_nothing_else() {
        let line = r#"{"kind":"status","status":{"format":"dmw-connector-status/1","summary":{"level":"needs_you","label":"Not connected to DMW yet","detail":"Open DMW."},"server":null,"connector_id":null,"turns_running":0,"approvals_waiting":0,"agents":[],"log_folder":"C:\\logs"}}"#;
        let Some(ConnectorLine::Status { status }) = parse_line(line) else { panic!("not a status") };
        assert_eq!(status.summary.level, Level::NeedsYou);
        assert_eq!(status.log_folder, "C:\\logs");
        assert_eq!(
            parse_line(r#"{"kind":"reply","request":"open_page","outcome":"browser_never"}"#),
            Some(ConnectorLine::Reply { request: "open_page".into(), outcome: "browser_never".into() })
        );
        assert_eq!(parse_line(r#"{"kind":"install_update"}"#), Some(ConnectorLine::InstallUpdate));
        assert_eq!(parse_line("Connecting to https://dmw.example.invalid"), None);
    }
}
