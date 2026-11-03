//! What the tray knows about connector updates, as one state machine (provider-updates report
//! §3, §5 item 4), and when it checks next. Pure: `updates.rs` does the network and installing.
//!
//! Flow: a check finds a newer signed release, it downloads in the background (staged), the
//! person chooses "Install", and the connector stops once its turns ended (`stop_when_idle`, the
//! connector's own decision), then it installs. Installing without the person's click stays off
//! until Johannes approves that policy (`install_when_idle`).
//!
//! Install can also be chosen before anything is downloaded: the Connectors page's Update button
//! (F159) reaches the tray at any moment. Then the choice rides on the check and the download
//! (`then_install`), and what they find installs as soon as it is verified, in one go.

use std::time::Duration;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum UpdateState {
    /// No check yet.
    Idle,
    /// `then_install`: the person already chose Install, so a release this check finds installs
    /// once it is downloaded and verified.
    Checking { then_install: bool },
    UpToDate,
    Downloading { version: String, then_install: bool },
    /// Downloaded and verified; waits for the person.
    Staged { version: String },
    /// Chosen: the connector finishes its turns and stops, then the release installs.
    Installing { version: String },
    /// The last check or download failed; the next one comes after a backoff.
    Failed { reason: String },
}

pub enum UpdateEvent {
    CheckStarted,
    NothingNewer,
    Found { version: String },
    Downloaded { version: String },
    Failed { reason: String },
    InstallChosen,
    /// The installer could not run; only this ends an install.
    InstallFailed { reason: String },
}

impl UpdateState {
    pub fn next(&self, event: UpdateEvent) -> UpdateState {
        use UpdateState::*;
        match (self, event) {
            // A staged or chosen update stays while later checks run: they only ask for newer ones.
            (Staged { .. } | Installing { .. }, UpdateEvent::CheckStarted | UpdateEvent::NothingNewer) => self.clone(),
            // An install ends only by its own failure; a check's failure leaves it running.
            (_, UpdateEvent::InstallFailed { reason }) => Failed { reason },
            (Installing { .. }, _) => self.clone(),
            // A check that starts while another runs or downloads keeps the person's choice.
            (_, UpdateEvent::CheckStarted) => Checking { then_install: self.install_chosen() },
            (_, UpdateEvent::NothingNewer) => UpToDate,
            (_, UpdateEvent::Found { version }) => Downloading { version, then_install: self.install_chosen() },
            (Downloading { then_install: true, .. }, UpdateEvent::Downloaded { version }) => Installing { version },
            (_, UpdateEvent::Downloaded { version }) => Staged { version },
            (Staged { .. }, UpdateEvent::Failed { .. }) => self.clone(),
            (_, UpdateEvent::Failed { reason }) => Failed { reason },
            (Staged { version }, UpdateEvent::InstallChosen) => Installing { version: version.clone() },
            (Downloading { version, .. }, UpdateEvent::InstallChosen) => Downloading { version: version.clone(), then_install: true },
            // Nothing downloaded yet: the choice starts a check that installs what it finds.
            (Idle | Checking { .. } | UpToDate | Failed { .. }, UpdateEvent::InstallChosen) => Checking { then_install: true },
        }
    }

    /// Whether the person chose Install before the release was downloaded.
    fn install_chosen(&self) -> bool {
        matches!(self, UpdateState::Checking { then_install: true } | UpdateState::Downloading { then_install: true, .. })
    }

    /// The version already downloaded, which a check need not offer again.
    pub fn staged_version(&self) -> Option<&str> {
        match self {
            UpdateState::Staged { version } | UpdateState::Installing { version } => Some(version),
            _ => None,
        }
    }

    /// The menu's line about updates.
    pub fn words(&self) -> String {
        match self {
            UpdateState::Idle => "Updates: not checked yet".into(),
            UpdateState::Checking { .. } => "Updates: checking…".into(),
            UpdateState::UpToDate => "Updates: up to date".into(),
            UpdateState::Downloading { version, .. } => format!("Updates: downloading {version}…"),
            UpdateState::Staged { version } => format!("Install update {version} and restart"),
            UpdateState::Installing { version } => format!("Update {version} installs once the current turns end…"),
            UpdateState::Failed { .. } => "Updates: the last check failed; trying again later".into(),
        }
    }
}

/// Johannes's preference via the research: as T3 Code does, check after startup, then every
/// four minutes while online.
pub const FIRST_CHECK_AFTER: Duration = Duration::from_secs(15);
pub const DEFAULT_CHECK_INTERVAL: Duration = Duration::from_secs(4 * 60);
const LONGEST_BACKOFF: Duration = Duration::from_secs(60 * 60);

/// The wait before the next check: the interval, doubled after each failure in a row up to an
/// hour, then spread by up to a quarter either way (`jitter` in -1.0..=1.0) so many PCs don't
/// ask the server in the same second.
pub fn next_check_after(interval: Duration, failures_in_a_row: u32, jitter: f64) -> Duration {
    let backed_off = interval.saturating_mul(2u32.saturating_pow(failures_in_a_row.min(16))).min(LONGEST_BACKOFF.max(interval));
    let spread = backed_off.as_secs_f64() * 0.25 * jitter.clamp(-1.0, 1.0);
    Duration::from_secs_f64((backed_off.as_secs_f64() + spread).max(1.0))
}

/// The recovery route (report §4 "Recover at the right boundary"): after an update, if the
/// connector of this version has not run once and failed `FAILURES_BEFORE_RECOVERY` times in a
/// row, the tray offers the last version that ran, as a signed release from the same channel.
pub const FAILURES_BEFORE_RECOVERY: u32 = 3;

pub fn recovery_version(current_version: &str, last_working_version: Option<&str>, failures_in_a_row: u32) -> Option<String> {
    match last_working_version {
        Some(working) if working != current_version && failures_in_a_row >= FAILURES_BEFORE_RECOVERY => Some(working.to_string()),
        _ => None,
    }
}

/// Whether the recovery route takes the release the server offers for the version the person
/// chose to go back to.
pub fn recovery_release_accepted(current_version: &str, chosen_version: &str, offered_version: &str) -> bool {
    offered_version == chosen_version && offered_version != current_version
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_found_release_is_staged_and_installs_only_when_chosen() {
        let staged = UpdateState::Idle
            .next(UpdateEvent::CheckStarted)
            .next(UpdateEvent::Found { version: "0.2.0".into() })
            .next(UpdateEvent::Downloaded { version: "0.2.0".into() });
        assert_eq!(staged, UpdateState::Staged { version: "0.2.0".into() });
        // Later checks leave it staged: nothing installs without the person.
        assert_eq!(staged.next(UpdateEvent::CheckStarted).next(UpdateEvent::NothingNewer), staged);
        let installing = staged.next(UpdateEvent::InstallChosen);
        assert_eq!(installing, UpdateState::Installing { version: "0.2.0".into() });
        assert_eq!(installing.next(UpdateEvent::CheckStarted), installing);
        assert_eq!(installing.next(UpdateEvent::Failed { reason: "offline".into() }), installing);
        assert!(matches!(installing.next(UpdateEvent::InstallFailed { reason: "disk full".into() }), UpdateState::Failed { .. }));
    }

    #[test]
    fn a_failed_check_keeps_a_staged_update_and_otherwise_says_it_failed() {
        let staged = UpdateState::Staged { version: "0.2.0".into() };
        assert_eq!(staged.next(UpdateEvent::Failed { reason: "offline".into() }), staged);
        assert!(matches!(UpdateState::Checking { then_install: false }.next(UpdateEvent::Failed { reason: "offline".into() }), UpdateState::Failed { .. }));
    }

    /// F159: the Connectors page's Update reaches the tray before anything is downloaded; one
    /// click then checks, downloads, verifies and installs, with no second click.
    #[test]
    fn install_chosen_before_the_download_installs_what_the_check_finds() {
        for before in [UpdateState::Idle, UpdateState::UpToDate, UpdateState::Failed { reason: "offline".into() }, UpdateState::Checking { then_install: false }] {
            let chosen = before.next(UpdateEvent::InstallChosen);
            assert_eq!(chosen, UpdateState::Checking { then_install: true }, "from {before:?}");
            let installing = chosen
                .next(UpdateEvent::CheckStarted)
                .next(UpdateEvent::Found { version: "0.2.0".into() })
                .next(UpdateEvent::Downloaded { version: "0.2.0".into() });
            assert_eq!(installing, UpdateState::Installing { version: "0.2.0".into() });
        }
        // Chosen while it downloads: it installs once verified.
        let downloading = UpdateState::Downloading { version: "0.2.0".into(), then_install: false };
        assert_eq!(downloading.next(UpdateEvent::InstallChosen).next(UpdateEvent::Downloaded { version: "0.2.0".into() }), UpdateState::Installing { version: "0.2.0".into() });
        // Nothing newer, or a failure, ends the choice: the next release waits for a click again.
        let chosen = UpdateState::Checking { then_install: true };
        assert_eq!(chosen.next(UpdateEvent::NothingNewer), UpdateState::UpToDate);
        assert!(matches!(chosen.next(UpdateEvent::Failed { reason: "offline".into() }), UpdateState::Failed { .. }));
        let later = chosen.next(UpdateEvent::NothingNewer).next(UpdateEvent::CheckStarted).next(UpdateEvent::Found { version: "0.3.0".into() }).next(UpdateEvent::Downloaded { version: "0.3.0".into() });
        assert_eq!(later, UpdateState::Staged { version: "0.3.0".into() });
        // Without the choice, a found release waits for the person, as before.
        let unchosen = UpdateState::Idle.next(UpdateEvent::CheckStarted).next(UpdateEvent::Found { version: "0.2.0".into() }).next(UpdateEvent::Downloaded { version: "0.2.0".into() });
        assert_eq!(unchosen, UpdateState::Staged { version: "0.2.0".into() });
    }

    #[test]
    fn checks_every_four_minutes_with_jitter_and_back_off_to_an_hour() {
        assert_eq!(next_check_after(DEFAULT_CHECK_INTERVAL, 0, 0.0), Duration::from_secs(240));
        assert_eq!(next_check_after(DEFAULT_CHECK_INTERVAL, 0, 1.0), Duration::from_secs(300));
        assert_eq!(next_check_after(DEFAULT_CHECK_INTERVAL, 0, -1.0), Duration::from_secs(180));
        assert_eq!(next_check_after(DEFAULT_CHECK_INTERVAL, 2, 0.0), Duration::from_secs(960));
        assert_eq!(next_check_after(DEFAULT_CHECK_INTERVAL, 30, 0.0), Duration::from_secs(3600));
    }

    #[test]
    fn offers_the_last_working_version_only_after_an_update_keeps_failing() {
        assert_eq!(recovery_version("0.2.0", Some("0.1.0"), 3), Some("0.1.0".into()));
        assert_eq!(recovery_version("0.2.0", Some("0.1.0"), 2), None);
        assert_eq!(recovery_version("0.2.0", Some("0.2.0"), 5), None);
        assert_eq!(recovery_version("0.2.0", None, 5), None);
    }

    /// Design note A2 (F159): going back installs the version the person chose, never another
    /// signed release the server puts in its place, such as an older one with a known flaw.
    #[test]
    fn going_back_installs_only_the_version_the_person_chose() {
        assert!(recovery_release_accepted("0.2.0", "0.1.7", "0.1.7"));
        assert!(!recovery_release_accepted("0.2.0", "0.1.7", "0.1.2"));
        assert!(!recovery_release_accepted("0.2.0", "0.1.7", "0.1.8"));
        assert!(!recovery_release_accepted("0.2.0", "0.1.7", "0.2.0"));
    }
}
