//! `dmw-connector://` links (F47, plan CI-4.3, CI-4.8):
//! - `pair?server=<origin>` from the web app's "Connect this PC": the person confirms the
//!   server, then the connector's own device flow pairs the PC (connector.md CN-2). The link
//!   carries no secret, and any web page can open it, so its shape is checked and the person
//!   confirms first.
//! - `agents` and `approvals`: the PC's own page, signed in, opened by this PC's connector.
//!   Whichever PC's browser opens the link, that PC answers.

use url::Url;

#[derive(Debug, PartialEq, Eq)]
pub enum Link {
    Pair { server_origin: String },
    Page { section: &'static str },
}

/// A link's meaning, or `None` for anything else. The scheme is the product's or a test
/// build's own (`dmw-connector`, `dmw-connector-<test>`).
pub fn parse(link: &Url) -> Option<Link> {
    if link.scheme() != "dmw-connector" && !link.scheme().starts_with("dmw-connector-") {
        return None;
    }
    match link.host_str()? {
        "agents" => Some(Link::Page { section: "agents" }),
        "approvals" => Some(Link::Page { section: "approvals" }),
        "pair" => {
            let server = link.query_pairs().find(|(key, _)| key == "server").map(|(_, value)| value.into_owned())?;
            let server = Url::parse(&server).ok()?;
            if !matches!(server.scheme(), "https" | "http") || server.host_str().is_none() {
                return None;
            }
            Some(Link::Pair { server_origin: server.origin().ascii_serialization() })
        }
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parsed(link: &str) -> Option<Link> {
        parse(&Url::parse(link).unwrap())
    }

    #[test]
    fn a_pairing_link_yields_the_server_origin_only() {
        assert_eq!(
            parsed("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid%2Fsome%2Fpath"),
            Some(Link::Pair { server_origin: "https://dmw.example.invalid".into() })
        );
    }

    #[test]
    fn the_pages_open_from_their_links_in_test_builds_too() {
        assert_eq!(parsed("dmw-connector://agents"), Some(Link::Page { section: "agents" }));
        assert_eq!(parsed("dmw-connector-test://approvals"), Some(Link::Page { section: "approvals" }));
    }

    #[test]
    fn other_links_are_refused() {
        for link in [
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
