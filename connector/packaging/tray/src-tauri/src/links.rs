//! `dmw-connector://pair?server=<origin>` from the "Connect this PC" button (F47).
//! The link carries no secret: pairing stays the connector's device flow (connector.md CN-2),
//! which opens the approval page in the browser where the person is signed in. Any web page can
//! open such a link, so the tray checks its shape and the person confirms the server first.

use tauri::AppHandle;
use url::Url;

#[derive(Debug, PartialEq, Eq)]
pub struct PairingLink {
    pub server_origin: String,
}

pub fn parse_pairing_link(link: &Url) -> Option<PairingLink> {
    if link.scheme() != "dmw-connector" || link.host_str() != Some("pair") {
        return None;
    }
    let server = link.query_pairs().find(|(key, _)| key == "server").map(|(_, value)| value.into_owned())?;
    let server = Url::parse(&server).ok()?;
    if !matches!(server.scheme(), "https" | "http") || server.host_str().is_none() {
        return None;
    }
    Some(PairingLink { server_origin: server.origin().ascii_serialization() })
}

pub fn open(app: &AppHandle, link: &Url) {
    let pairing = parse_pairing_link(link);
    crate::trace(&match &pairing {
        Some(pairing) => format!("pairing link for {}", pairing.server_origin),
        None => "refused link".to_string(),
    });
    match pairing {
        // Stub (plan CI-3): ask "Connect this PC to <origin>?", then run the connector's
        // `pair <origin>`, which opens the approval page and writes its own `[[servers]]`.
        Some(pairing) => crate::tray::notify(
            app,
            "Connect this PC?",
            &format!("{} asks to use this PC. Confirming and pairing come with plan CI-3.", pairing.server_origin),
        ),
        None => crate::tray::notify(app, "DMW Connector", "This link is not a DMW pairing link; nothing was done."),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_pairing_link_yields_the_server_origin() {
        let link = Url::parse("dmw-connector://pair?server=https%3A%2F%2Fdmw.example.invalid%2Fsome%2Fpath").unwrap();
        assert_eq!(parse_pairing_link(&link), Some(PairingLink { server_origin: "https://dmw.example.invalid".into() }));
    }

    #[test]
    fn other_links_are_refused() {
        for link in [
            "dmw-connector://pair?server=file%3A%2F%2F%2Fetc",
            "dmw-connector://pair",
            "dmw-connector://run?server=https%3A%2F%2Fdmw.example.invalid",
        ] {
            assert_eq!(parse_pairing_link(&Url::parse(link).unwrap()), None, "{link}");
        }
    }
}
