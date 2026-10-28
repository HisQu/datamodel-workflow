//! The connector's setup offer (`dmw-connector agents offer`, connector/src/agentPrograms/
//! programSetup.ts): the bundled agent programs it would download with the connector. When this
//! PC is connected, the tray asks the person about each in the connector's words, Download
//! first (Johannes, 27 Oct: an opt-out), and passes the answers to `pair`. Where the person's
//! own install is found, the connector proposes theirs and nothing is asked.

use serde::Deserialize;

const FORMAT: &str = "dmw-connector-agent-offer/1";

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Program {
    Bundled,
    Own,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
pub struct OfferedAgent {
    pub agent_id: String,
    pub proposed: Program,
    /// The question to ask; `None` where the connector proposes the person's own install.
    pub question: Option<String>,
}

#[derive(Deserialize)]
struct Offer {
    format: String,
    agents: Vec<OfferedAgent>,
}

/// The agents on the connector's offer line; none for any other output, so the setup goes on
/// without questions and the PC's page offers the programs instead.
pub fn parse_offer(output: &str) -> Vec<OfferedAgent> {
    output
        .lines()
        .filter_map(|line| serde_json::from_str::<Offer>(line.trim()).ok())
        .find(|offer| offer.format == FORMAT)
        .map(|offer| offer.agents)
        .unwrap_or_default()
}

/// `pair`'s `--program <agent>=bundled|own` for each agent: the person's answer where a question
/// is asked (`ask` tells whether they chose Download), the connector's proposal otherwise.
pub fn pair_arguments(agents: &[OfferedAgent], mut ask: impl FnMut(&str) -> bool) -> Vec<String> {
    agents
        .iter()
        .flat_map(|agent| {
            let program = match &agent.question {
                Some(question) if ask(question) => Program::Bundled,
                Some(_) => Program::Own,
                None => agent.proposed,
            };
            let program = match program {
                Program::Bundled => "bundled",
                Program::Own => "own",
            };
            ["--program".to_string(), format!("{}={program}", agent.agent_id)]
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    const OFFER: &str = r#"{"format":"dmw-connector-agent-offer/1","agents":[{"agent_id":"claude-code","name":"Claude Code","version":"1.0.0","size_bytes":260000000,"own_path":null,"proposed":"bundled","question":"Download Claude Code with the connector (260 MB)?"},{"agent_id":"codex","name":"Codex","version":"1.0.0","size_bytes":null,"own_path":"C:\\fictional\\codex.exe","proposed":"own","question":null}]}"#;

    #[test]
    fn reads_the_connectors_offer_and_nothing_else() {
        let agents = parse_offer(&format!("some other line\n{OFFER}\n"));
        assert_eq!(agents.iter().map(|agent| agent.agent_id.as_str()).collect::<Vec<_>>(), ["claude-code", "codex"]);
        assert_eq!(parse_offer(r#"{"format":"dmw-connector-agent-offer/2","agents":[]}"#), vec![]);
        assert_eq!(parse_offer("Unknown command agents offer."), vec![]);
    }

    #[test]
    fn asks_only_where_the_connector_asks_and_passes_every_answer_to_pair() {
        let agents = parse_offer(OFFER);
        let mut asked = vec![];
        let downloaded = pair_arguments(&agents, |question| {
            asked.push(question.to_string());
            true
        });
        assert_eq!(asked, ["Download Claude Code with the connector (260 MB)?"]);
        assert_eq!(downloaded, ["--program", "claude-code=bundled", "--program", "codex=own"]);
        assert_eq!(pair_arguments(&agents, |_| false), ["--program", "claude-code=own", "--program", "codex=own"]);
        assert!(pair_arguments(&[], |_| true).is_empty());
    }
}
