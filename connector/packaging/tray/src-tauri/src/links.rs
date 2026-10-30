//! The one `dmw-connector://` link (F47, plan CI-4.3): `pair?server=<origin>&ticket=<ticket>`
//! from the web app's "Connect this PC", before a PC is paired. Any web page can open it, so
//! its shape is checked and the person confirms first, on this PC: the server, and the account
//! the link's ticket pairs with, as that server names it (F122). The ticket is the account's
//! approval, made in its signed-in page, so the connector's device flow (connector.md CN-2)
//! pairs without the browser's approval page; a link without one, or one whose account the
//! server doesn't name, pairs the old way, approved in the browser. Once a PC is paired, the
//! web app asks its connector through the server instead (connector.md TA-5).

use serde::Deserialize;
use url::Url;

/// A pairing link's server, and its ticket when it carries a well-formed one.
#[derive(Debug, PartialEq, Eq)]
pub struct PairingLink {
    pub server_origin: String,
    pub ticket: Option<String>,
}

/// The pairing link's parts, or `None` for anything else. The scheme is the product's or a
/// test build's own (`dmw-connector`, `dmw-connector-<test>`).
pub fn pairing_link(link: &Url) -> Option<PairingLink> {
    if link.scheme() != "dmw-connector" && !link.scheme().starts_with("dmw-connector-") {
        return None;
    }
    if link.host_str()? != "pair" {
        return None;
    }
    let parameter = |name: &str| link.query_pairs().find(|(key, _)| key == name).map(|(_, value)| value.into_owned());
    let server = Url::parse(&parameter("server")?).ok()?;
    if !matches!(server.scheme(), "https" | "http") || server.host_str().is_none() {
        return None;
    }
    Some(PairingLink { server_origin: server.origin().ascii_serialization(), ticket: parameter("ticket").filter(|ticket| is_ticket(ticket)) })
}

/// A ticket as the server makes them: its prefix, then URL-safe base64.
fn is_ticket(text: &str) -> bool {
    text.len() <= 100 && text.strip_prefix("dmwp_").is_some_and(|rest| !rest.is_empty() && rest.bytes().all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_'))
}

/// The account `pair --ticket-stdin --look-up` printed: its email, which nobody else's account
/// can have; `None` when the server named none.
pub fn ticket_account(output: &str) -> Option<String> {
    #[derive(Deserialize)]
    struct LookedUp {
        account: Option<Account>,
    }
    #[derive(Deserialize)]
    struct Account {
        email: String,
    }
    let looked_up: LookedUp = output.lines().rev().find_map(|line| serde_json::from_str(line).ok())?;
    let email = looked_up.account?.email;
    (!email.is_empty() && !email.chars().any(char::is_control)).then_some(email)
}

/// What the person confirms before this PC pairs.
pub fn confirmation(server_origin: &str, account: Option<&str>) -> String {
    match account {
        Some(email) => crate::texts::render("confirmAccount", &[("server", server_origin), ("account", email)]),
        None => crate::texts::render("confirmBrowser", &[("server", server_origin)]),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parsed(link: &str) -> Option<PairingLink> {
        pairing_link(&Url::parse(link).unwrap())
    }

    fn server_only(origin: &str) -> Option<PairingLink> {
        Some(PairingLink { server_origin: origin.into(), ticket: None })
    }

    #[test]
    fn a_pairing_link_yields_the_server_origin_only_in_test_builds_too() {
        assert_eq!(parsed("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid%2Fsome%2Fpath"), server_only("https://dmw.example.invalid"));
        assert_eq!(parsed("dmw-connector-test://pair?server=https%3A%2F%2Fdmw.example.invalid"), server_only("https://dmw.example.invalid"));
    }

    #[test]
    fn a_well_formed_ticket_comes_with_the_server_and_any_other_is_dropped() {
        assert_eq!(
            parsed("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid&ticket=dmwp_Fictional-ticket_1"),
            Some(PairingLink { server_origin: "https://dmw.example.invalid".into(), ticket: Some("dmwp_Fictional-ticket_1".into()) })
        );
        for ticket in ["dmwd_device-code", "dmwp_", "dmwp_a%20b", "dmwp_%0Aline"] {
            assert_eq!(parsed(&format!("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid&ticket={ticket}")), server_only("https://dmw.example.invalid"), "{ticket}");
        }
    }

    #[test]
    fn other_links_are_refused() {
        for link in [
            "dmw-connector://agents",
            "dmw-connector://approvals",
            "dmw-connector://pair?server=file%3A%2F%2F%2Fetc",
            "dmw-connector://pair",
            "dmw-connector://pair?ticket=dmwp_fictional",
            "dmw-connector://run?server=https%3A%2F%2Fdmw.example.invalid",
            "https://agents",
            "other://agents",
        ] {
            assert_eq!(parsed(link), None, "{link}");
        }
    }

    #[test]
    fn the_person_confirms_the_account_the_server_names_and_nothing_else() {
        assert_eq!(ticket_account("{\"account\":{\"email\":\"cora@example.invalid\"}}\n").as_deref(), Some("cora@example.invalid"));
        for output in ["{\"account\":null}", "", "not json", "{\"account\":{\"email\":\"cora@example.invalid\\nsomeone else\"}}"] {
            assert_eq!(ticket_account(output), None, "{output}");
        }
        assert!([
            "Connect this PC to https://dmw.example.invalid as cora@example.invalid?",
            "Diesen PC als cora@example.invalid mit https://dmw.example.invalid verbinden?",
        ].contains(&confirmation("https://dmw.example.invalid", Some("cora@example.invalid")).as_str()));
        assert!([
            "Connect this PC to https://dmw.example.invalid? Approve it in your browser.",
            "Diesen PC mit https://dmw.example.invalid verbinden? Geben Sie ihn im Browser frei.",
        ].contains(&confirmation("https://dmw.example.invalid", None).as_str()));
    }
}
