//! The one `dmw-connector://` link (F47, plan CI-4.3): `pair?server=<origin>` from the web
//! app's "Connect this PC", before a PC is paired. The person confirms the server, then the
//! connector's own device flow pairs the PC (connector.md CN-2). The link carries no secret,
//! and any web page can open it, so its shape is checked and the person confirms first. Once a
//! PC is paired, the web app asks its connector through the server instead (connector.md TA-5).

use url::Url;

/// The server origin a pairing link names, or `None` for anything else. The scheme is the
/// product's or a test build's own (`dmw-connector`, `dmw-connector-<test>`).
pub fn pairing_server(link: &Url) -> Option<String> {
    if link.scheme() != "dmw-connector" && !link.scheme().starts_with("dmw-connector-") {
        return None;
    }
    if link.host_str()? != "pair" {
        return None;
    }
    let server = link.query_pairs().find(|(key, _)| key == "server").map(|(_, value)| value.into_owned())?;
    let server = Url::parse(&server).ok()?;
    if !matches!(server.scheme(), "https" | "http") || server.host_str().is_none() {
        return None;
    }
    Some(server.origin().ascii_serialization())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parsed(link: &str) -> Option<String> {
        pairing_server(&Url::parse(link).unwrap())
    }

    #[test]
    fn a_pairing_link_yields_the_server_origin_only_in_test_builds_too() {
        assert_eq!(
            parsed("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid%2Fsome%2Fpath"),
            Some("https://dmw.example.invalid".into())
        );
        assert_eq!(parsed("dmw-connector-test://pair?server=https%3A%2F%2Fdmw.example.invalid"), Some("https://dmw.example.invalid".into()));
    }

    #[test]
    fn other_links_are_refused() {
        for link in [
            "dmw-connector://agents",
            "dmw-connector://approvals",
            "dmw-connector://pair?server=file%3A%2F%2F%2Fetc",
            "dmw-connector://pair",
            "dmw-connector://run?server=https%3A%2F%2Fdmw.example.invalid",
            "https://agents",
            "other://agents",
        ] {
            assert_eq!(parsed(link), None, "{link}");
        }
    }
}
