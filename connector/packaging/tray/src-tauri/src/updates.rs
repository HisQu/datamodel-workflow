//! Signed updates of the DMW Connector (O-5; provider-updates report §3, §5 item 4): the one seam
//! for how the tray keeps the connector current. The connector and the exact, tested ACP adapters
//! it carries ship as one release, so one update brings both; there is no separate adapter
//! updater (option b). The agent programs update themselves (O-3).
//!
//! - The manifest comes from DMW's own release channel, the paired server's
//!   `/api/connectors/releases/latest.json` in Tauri's format. The tray names the version it runs and
//!   the one it already downloaded, so the server answers `204 No Content` when nothing is newer:
//!   a conditional request in the updater's own terms.
//! - Checks: after startup, then every four minutes while online (T3 Code's rhythm), with jitter,
//!   and backoff after failures (`update_state::next_check_after`).
//! - Every update is signed with DMW's updater key and bound to its version; the public key is
//!   built in from `tauri.conf.json` (`plugins.updater.pubkey`, docs/connector-release.md RE-1).
//!   The server can't forge an update, only withhold one.
//! - A newer release downloads in the background and waits; it installs when the person chooses
//!   Install, in the tray menu or with Update on the web app's Connectors page (the connector
//!   passes that on, F159), after the connector finished its turns and stopped (its own
//!   `stop_when_idle`). Installing without the click is a setting that stays off until Johannes
//!   approves it.
//! - Recovery: when a new version's connector keeps failing before it ever ran, the tray offers
//!   the last version that ran, as a signed release from `/connectors/releases/versions/<v>/`,
//!   and installs that version only.
//!
//! The release job's hourly candidate check and the fleet canary come later; they only change
//! what the channel publishes, not this file.

use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Mutex;

use tauri::{AppHandle, Manager};
use tauri_plugin_updater::{Update, UpdaterExt};
use url::Url;

use crate::connector::Connector;
use crate::status::Level;
use crate::tray_state::TrayState;
use crate::update_state::{admit, next_check_after, recovery_release_accepted, recovery_version, Admitted, Progress, Then, UpdateEvent, UpdateState, FIRST_CHECK_AFTER};

const REQUEST_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(60);

pub struct Updates {
    /// The state, and whether a check, download or recovery runs: one lock for both.
    progress: Mutex<Progress>,
    /// The downloaded, verified release, while it waits to be installed.
    staged: Mutex<Option<(Update, Vec<u8>)>>,
    failed_checks: AtomicU32,
    /// Unexpected connector exits since it last ran: the recovery route's evidence.
    connector_failures: AtomicU32,
}

impl Updates {
    pub fn new() -> Self {
        Self { progress: Mutex::new(Progress::new()), staged: Mutex::new(None), failed_checks: AtomicU32::new(0), connector_failures: AtomicU32::new(0) }
    }

    pub fn state(&self) -> UpdateState {
        self.progress.lock().unwrap().state().clone()
    }
}

/// The one check, download or recovery that runs (`update_state::admit`); its end, on every way
/// out, may start the check an install chosen meanwhile still needs.
fn begin(app: &AppHandle) -> Option<Admitted<'_, impl FnMut(Then) + '_>> {
    admit(&app.state::<Updates>().inner().progress, move |then| follow(app, then))
}

fn follow(app: &AppHandle, then: Then) {
    match then {
        Then::Nothing => {}
        Then::Install => install(app),
        Then::Check => check_now(app),
    }
}

fn current_version(app: &AppHandle) -> String {
    app.package_info().version.to_string()
}

/// The release channel's manifest on the server this PC is paired with, conditional on the
/// versions the tray has: the server answers 204 when neither is behind its latest release.
/// It names this tray's platform as the manifest's keys do (`darwin-aarch64`; the updater fills
/// in `{{target}}`, the system, and `{{arch}}`), so a release that lacks this platform's files
/// keeps the tray on its version.
pub fn manifest_url(server_origin: &str, current: &str, staged: Option<&str>) -> Option<Url> {
    let mut url = Url::parse(server_origin).ok()?.join("/api/connectors/releases/latest.json").ok()?;
    url.query_pairs_mut().append_pair("current", current);
    if let Some(staged) = staged {
        url.query_pairs_mut().append_pair("staged", staged);
    }
    url.query_pairs_mut().append_pair("platform", "{{target}}-{{arch}}");
    Some(url)
}

/// One version's manifest, for the recovery route.
pub fn version_manifest_url(server_origin: &str, version: &str) -> Option<Url> {
    Url::parse(server_origin).ok()?.join(&format!("/api/connectors/releases/versions/{version}/latest.json")).ok()
}

fn apply(app: &AppHandle, event: UpdateEvent) -> UpdateState {
    let updates = app.state::<Updates>();
    let (then, next) = {
        let mut progress = updates.progress.lock().unwrap();
        let then = progress.apply(event);
        (then, progress.state().clone())
    };
    crate::trace(&format!("update: {}", next.words()));
    crate::tray::show(app, &app.state::<Connector>().state());
    follow(app, then);
    next
}

/// Called with every tray state: records the version that ran and the server it ran with (the
/// recovery route needs both when a later version fails before it reports anything), and counts
/// failures.
pub fn on_tray_state(app: &AppHandle, state: &TrayState) {
    let updates = app.state::<Updates>();
    match state {
        TrayState::Running(status) if matches!(status.summary.level, Level::Ready | Level::NeedsYou) => {
            updates.connector_failures.store(0, Ordering::SeqCst);
            let version = current_version(app);
            let settings = crate::settings::load(app);
            if settings.last_working_version.as_deref() != Some(version.as_str()) || (status.server.is_some() && settings.last_server != status.server) {
                let server = status.server.clone();
                crate::settings::change(app, |settings| {
                    settings.last_working_version = Some(version);
                    if server.is_some() {
                        settings.last_server = server;
                    }
                });
            }
        }
        TrayState::Stopped { summary, .. } if summary.level == Level::Error => {
            updates.connector_failures.fetch_add(1, Ordering::SeqCst);
        }
        _ => {}
    }
}

/// The version to offer for going back, if the current one keeps failing.
pub fn recovery_offer(app: &AppHandle) -> Option<String> {
    let failures = app.state::<Updates>().connector_failures.load(Ordering::SeqCst);
    recovery_version(&current_version(app), crate::settings::load(app).last_working_version.as_deref(), failures)
}

/// Checks after startup, then at the configured interval while online, with jitter and backoff.
pub fn start_checking(app: &AppHandle) {
    let app = app.clone();
    std::thread::spawn(move || {
        std::thread::sleep(FIRST_CHECK_AFTER);
        loop {
            tauri::async_runtime::block_on(check(&app, false));
            let failures = app.state::<Updates>().failed_checks.load(Ordering::SeqCst);
            std::thread::sleep(next_check_after(crate::settings::load(&app).update_check_interval(), failures, jitter()));
        }
    });
}

/// A spread in -1.0..=1.0 without a random number crate: the clock's nanoseconds.
fn jitter() -> f64 {
    let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |elapsed| elapsed.subsec_nanos());
    f64::from(nanos % 2001) / 1000.0 - 1.0
}

/// "Check for updates now" in the menu: the same check, saying what it found.
pub fn check_now(app: &AppHandle) {
    let app = app.clone();
    tauri::async_runtime::spawn(async move { check(&app, true).await });
}

/// The server to ask, while the connector is online with one.
fn online_server(app: &AppHandle) -> Option<String> {
    match app.state::<Connector>().state() {
        TrayState::Running(status) if status.summary.level != Level::Error => status.server,
        _ => None,
    }
}

async fn check(app: &AppHandle, asked: bool) {
    let say = |text: &str| {
        if asked {
            crate::tray::notify(app, "DMW Connector updates", text);
        }
    };
    let Some(_operation) = begin(app) else {
        return say("An update check or install is already under way.");
    };
    let updates = app.state::<Updates>();
    // A chosen install needs the check it was waiting for; without one it ends here, as Failed.
    let Some(url) = online_server(app).and_then(|server| manifest_url(&server, &current_version(app), updates.state().staged_version())) else {
        if matches!(updates.state(), UpdateState::Checking { then_install: true }) {
            apply(app, UpdateEvent::Failed { reason: "not connected".into() });
        }
        return say("The connector isn't connected to a DMW server, so there is nowhere to ask.");
    };
    apply(app, UpdateEvent::CheckStarted);
    let found = match app.updater_builder().endpoints(vec![url]).and_then(|builder| builder.timeout(REQUEST_TIMEOUT).build()) {
        Ok(updater) => updater.check().await,
        Err(error) => Err(error),
    };
    match found {
        Ok(None) => {
            updates.failed_checks.store(0, Ordering::SeqCst);
            apply(app, UpdateEvent::NothingNewer);
            say("DMW Connector is up to date.");
        }
        Ok(Some(update)) => {
            updates.failed_checks.store(0, Ordering::SeqCst);
            stage(app, update, asked, false).await;
        }
        Err(error) => {
            updates.failed_checks.fetch_add(1, Ordering::SeqCst);
            crate::trace(&format!("update check failed: {error}"));
            apply(app, UpdateEvent::Failed { reason: error.to_string() });
            say("The update check failed; the tray tries again later.");
        }
    }
}

/// Downloads a release in the background; the updater verifies its signature before install.
/// `chosen`: the person already chose to install this one, so it installs once verified.
async fn stage(app: &AppHandle, update: Update, asked: bool, chosen: bool) {
    let version = update.version.clone();
    apply(app, UpdateEvent::Found { version: version.clone(), chosen });
    match update.download(|_, _| {}, || {}).await {
        Ok(bytes) => {
            *app.state::<Updates>().staged.lock().unwrap() = Some((update, bytes));
            // Install already chosen: `apply` starts it.
            if let UpdateState::Staged { .. } = apply(app, UpdateEvent::Downloaded { version: version.clone() }) {
                crate::tray::notify(app, "A DMW Connector update is ready", &format!("Version {version} installs when you choose Install in the tray menu."));
                if crate::settings::load(app).install_when_idle {
                    choose_install(app);
                }
            }
        }
        Err(error) => {
            app.state::<Updates>().failed_checks.fetch_add(1, Ordering::SeqCst);
            crate::trace(&format!("update download failed: {error}"));
            apply(app, UpdateEvent::Failed { reason: error.to_string() });
            if asked {
                crate::tray::notify(app, "DMW Connector updates", "The update could not be downloaded; the tray tries again later.");
            }
        }
    }
}

/// The person chose Install in the tray menu, or Update on the web app's Connectors page (F159,
/// passed on by the connector): whatever the tray has so far, it ends installed. A downloaded
/// release installs now; one that is downloading installs once verified; otherwise the check
/// that runs, or one started for it (`Then::Check`), installs what it finds.
pub fn choose_install(app: &AppHandle) {
    apply(app, UpdateEvent::InstallChosen);
}

/// Lets the connector finish its turns and stop (its executable is replaced), then installs the
/// staged release and restarts.
fn install(app: &AppHandle) {
    let Some((update, bytes)) = app.state::<Updates>().staged.lock().unwrap().take() else { return };
    crate::tray::notify(app, "Updating DMW Connector", &format!("Version {} installs once the current turns end; the connector restarts by itself.", update.version));
    crate::connector::stop_when_idle_then(app, move |app| {
        if let Err(error) = update.install(bytes) {
            crate::trace(&format!("update install failed: {error}"));
            apply(app, UpdateEvent::InstallFailed { reason: error.to_string() });
            crate::tray::notify(app, "DMW Connector", "The update could not be installed; the connector starts again as it was.");
            return crate::connector::start(app);
        }
        app.restart();
    });
}

/// The recovery route: installs `version`, the last one that ran, from the same signed channel.
pub fn recover(app: &AppHandle, version: String) {
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let Some(_operation) = begin(&app) else {
            return crate::tray::notify(&app, "DMW Connector", "An update check or install is under way; choose going back again in a moment.");
        };
        // The failing version may never have reported its server: the last one that ran did.
        let server = app.state::<Connector>().state().status().and_then(|status| status.server.clone()).or_else(|| crate::settings::load(&app).last_server);
        let Some(url) = server.as_deref().and_then(|server| version_manifest_url(server, &version)) else {
            return crate::tray::notify(&app, "DMW Connector", "The tray doesn't know the server to fetch the earlier version from.");
        };
        let chosen = version.clone();
        let earlier = match app
            .updater_builder()
            .version_comparator(move |current, release| recovery_release_accepted(&current.to_string(), &chosen, &release.version.to_string()))
            .endpoints(vec![url])
            .and_then(|builder| builder.timeout(REQUEST_TIMEOUT).build())
        {
            Ok(updater) => updater.check().await,
            Err(error) => Err(error),
        };
        match earlier {
            // Going back was chosen: it installs once downloaded and verified, and only then.
            Ok(Some(update)) => stage(&app, update, true, true).await,
            _ => crate::tray::notify(&app, "DMW Connector", &format!("Version {version} is not on the server's release channel any more.")),
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn asks_the_paired_servers_release_channel_conditionally() {
        // The updater's variables encoded as the url crate writes them, the form it fills in.
        let platform = "platform=%7B%7Btarget%7D%7D-%7B%7Barch%7D%7D";
        assert_eq!(
            manifest_url("https://dmw.example.invalid", "0.1.0", None).unwrap().as_str(),
            format!("https://dmw.example.invalid/api/connectors/releases/latest.json?current=0.1.0&{platform}")
        );
        assert_eq!(
            manifest_url("http://127.0.0.1:8000", "0.1.0", Some("0.2.0")).unwrap().as_str(),
            format!("http://127.0.0.1:8000/api/connectors/releases/latest.json?current=0.1.0&staged=0.2.0&{platform}")
        );
        assert_eq!(
            version_manifest_url("https://dmw.example.invalid", "0.1.0").unwrap().as_str(),
            "https://dmw.example.invalid/api/connectors/releases/versions/0.1.0/latest.json"
        );
        assert!(manifest_url("not a url", "0.1.0", None).is_none());
    }
    /// The release job's signing, end to end with a throwaway key (`just test-tray-update-signing`):
    /// `tauri signer sign` signs a stand-in installer, the release manifest names it, and the check
    /// the updater makes accepts it, refuses it changed, and finds the version it was signed for
    /// (`requireSignedVersion`).
    #[test]
    #[ignore = "needs a throwaway key and a signed file: just test-tray-update-signing"]
    fn a_release_signature_verifies_as_the_updater_checks_it() {
        use base64::Engine as _;
        let decode = |text: &str| String::from_utf8(base64::engine::general_purpose::STANDARD.decode(text.trim()).unwrap()).unwrap();
        let folder = std::path::PathBuf::from(std::env::var("DMW_TEST_SIGNING_FOLDER").unwrap());
        let version = std::env::var("DMW_TEST_SIGNED_VERSION").unwrap();
        let manifest: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(folder.join("latest.json")).unwrap()).unwrap();
        assert_eq!(manifest["version"], version.as_str());
        let release = &manifest["platforms"]["windows-x86_64"];
        let signed = std::fs::read(folder.join(release["url"].as_str().unwrap())).unwrap();
        let public_key = minisign_verify::PublicKey::decode(&decode(&std::fs::read_to_string(folder.join("key.pub")).unwrap())).unwrap();
        let signature = minisign_verify::Signature::decode(&decode(release["signature"].as_str().unwrap())).unwrap();
        public_key.verify(&signed, &signature, true).unwrap();
        let mut changed = signed.clone();
        changed[0] ^= 1;
        assert!(public_key.verify(&changed, &signature, true).is_err());
        // What `requireSignedVersion` reads: the version the signature was made for.
        assert!(signature.trusted_comment().split('\t').any(|field| *field == format!("version:{version}")), "{}", signature.trusted_comment());
    }
}
