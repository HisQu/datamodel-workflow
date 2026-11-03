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
//!
//! `Progress` holds the state with whether a check, download or recovery runs, so `updates.rs`
//! keeps both under one lock: one such operation at a time, and a release starts installing only
//! when the state enters `Installing` (Sol r1 S2, F159).

use std::sync::Mutex;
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
    /// `chosen`: the person already chose to install this release (going back to the last
    /// version that ran), so it installs once downloaded and verified, and a failed download
    /// ends that choice with it.
    Found { version: String, chosen: bool },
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
            (_, UpdateEvent::Found { version, chosen }) => Downloading { version, then_install: chosen || self.install_chosen() },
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

/// What the tray does after a change of `Progress`.
#[derive(Debug, PartialEq, Eq)]
pub enum Then {
    Nothing,
    /// The state entered `Installing`: install the staged release, once.
    Install,
    /// Install was chosen with nothing to install yet and no operation running to carry the
    /// choice: start a check.
    Check,
}

/// The update state, and whether a check, download or recovery runs now.
#[derive(Debug)]
pub struct Progress {
    state: UpdateState,
    running: bool,
}

impl Progress {
    pub const fn new() -> Self {
        Self { state: UpdateState::Idle, running: false }
    }

    pub fn state(&self) -> &UpdateState {
        &self.state
    }

    /// Admits an operation: none runs and no install is under way, since nothing else is
    /// fetched while an install waits for the connector's turns. Only `admit` calls it.
    fn begin(&mut self) -> bool {
        if self.running || matches!(self.state, UpdateState::Installing { .. }) {
            return false;
        }
        self.running = true;
        true
    }

    /// Ends the running operation. A choice to install that came after its last event finds no
    /// operation to carry it, so it asks for a check. Only `Admitted`'s drop calls it.
    fn end(&mut self) -> Then {
        self.running = false;
        self.follow_choice()
    }

    pub fn apply(&mut self, event: UpdateEvent) -> Then {
        let installing_already = matches!(self.state, UpdateState::Installing { .. });
        self.state = self.state.next(event);
        if !installing_already && matches!(self.state, UpdateState::Installing { .. }) {
            return Then::Install;
        }
        self.follow_choice()
    }

    fn follow_choice(&self) -> Then {
        if !self.running && self.state == (UpdateState::Checking { then_install: true }) {
            Then::Check
        } else {
            Then::Nothing
        }
    }
}

/// A running check, download or recovery, admitted by `admit`. Dropping it, on every way out of
/// the operation, ends it and hands what follows to `then`.
pub struct Admitted<'a, F: FnMut(Then)> {
    progress: &'a Mutex<Progress>,
    then: F,
}

/// Admits an operation if none runs. The lock is let go before anything else happens, and a
/// refusal builds nothing, so it leaves the running operation alone (Sol r2 S4).
pub fn admit<F: FnMut(Then)>(progress: &Mutex<Progress>, then: F) -> Option<Admitted<'_, F>> {
    let admitted = progress.lock().unwrap().begin();
    admitted.then(|| Admitted { progress, then })
}

impl<F: FnMut(Then)> Drop for Admitted<'_, F> {
    fn drop(&mut self) {
        let then = self.progress.lock().unwrap().end();
        (self.then)(then);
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
            .next(UpdateEvent::Found { version: "0.2.0".into(), chosen: false })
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
                .next(UpdateEvent::Found { version: "0.2.0".into(), chosen: false })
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
        let later = chosen.next(UpdateEvent::NothingNewer).next(UpdateEvent::CheckStarted).next(UpdateEvent::Found { version: "0.3.0".into(), chosen: false }).next(UpdateEvent::Downloaded { version: "0.3.0".into() });
        assert_eq!(later, UpdateState::Staged { version: "0.3.0".into() });
        // Without the choice, a found release waits for the person, as before.
        let unchosen = UpdateState::Idle.next(UpdateEvent::CheckStarted).next(UpdateEvent::Found { version: "0.2.0".into(), chosen: false }).next(UpdateEvent::Downloaded { version: "0.2.0".into() });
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

    fn found(version: &str) -> UpdateEvent {
        UpdateEvent::Found { version: version.into(), chosen: false }
    }

    fn downloaded(version: &str) -> UpdateEvent {
        UpdateEvent::Downloaded { version: version.into() }
    }

    /// Sol r1 S2 (F159): checks come from the timer, the tray menu, the Connectors page and the
    /// recovery route, at any moment; one runs at a time, and none while an install waits.
    #[test]
    fn one_check_download_or_recovery_runs_at_a_time() {
        let mut progress = Progress::new();
        assert!(progress.begin());
        assert!(!progress.begin(), "a second operation while one runs");
        assert_eq!(progress.end(), Then::Nothing);
        assert!(progress.begin());
        progress.apply(UpdateEvent::CheckStarted);
        progress.apply(found("0.2.0"));
        progress.apply(downloaded("0.2.0"));
        progress.end();
        assert_eq!(progress.apply(UpdateEvent::InstallChosen), Then::Install);
        assert!(!progress.begin(), "an operation while the install waits for the connector's turns");
    }

    /// Sol r1 S2 (F159): the staged release installs once, however many choices and late events
    /// arrive after the install began.
    #[test]
    fn a_release_starts_installing_once() {
        let mut progress = Progress::new();
        assert!(progress.begin());
        progress.apply(UpdateEvent::CheckStarted);
        progress.apply(found("0.2.0"));
        assert_eq!(progress.apply(UpdateEvent::InstallChosen), Then::Nothing, "chosen while it downloads");
        assert_eq!(progress.apply(downloaded("0.2.0")), Then::Install);
        for late in [UpdateEvent::InstallChosen, UpdateEvent::CheckStarted, found("0.3.0"), downloaded("0.3.0"), UpdateEvent::InstallChosen] {
            assert_eq!(progress.apply(late), Then::Nothing);
        }
        assert_eq!(progress.end(), Then::Nothing);
        assert_eq!(progress.state(), &UpdateState::Installing { version: "0.2.0".into() });
    }

    /// F159: Update on the Connectors page installs whatever the tray has so far. Chosen while a
    /// check runs, the check carries it; chosen after that check's last event, the end of the
    /// check starts another, so the choice is never left waiting.
    #[test]
    fn install_chosen_with_nothing_downloaded_always_gets_a_check() {
        let mut idle = Progress::new();
        assert_eq!(idle.apply(UpdateEvent::InstallChosen), Then::Check);

        let mut during = Progress::new();
        assert!(during.begin());
        during.apply(UpdateEvent::CheckStarted);
        assert_eq!(during.apply(UpdateEvent::InstallChosen), Then::Nothing);
        during.apply(found("0.2.0"));
        assert_eq!(during.apply(downloaded("0.2.0")), Then::Install);

        let mut after = Progress::new();
        assert!(after.begin());
        after.apply(UpdateEvent::CheckStarted);
        after.apply(UpdateEvent::NothingNewer);
        assert_eq!(after.apply(UpdateEvent::InstallChosen), Then::Nothing);
        assert_eq!(after.end(), Then::Check);
    }

    /// Sol r2 S4 (F159): "Check for updates now" while a download runs is refused at once; the
    /// refusal neither blocks nor ends the running operation, and only that operation's own end
    /// ends it and hands on what follows.
    #[test]
    fn a_refused_admission_returns_and_leaves_the_running_operation_alone() {
        use std::sync::{mpsc, Arc};
        let progress = Arc::new(Mutex::new(Progress::new()));
        let ends = Arc::new(Mutex::new(Vec::new()));
        let recorded = ends.clone();
        let running = admit(&progress, move |then| recorded.lock().unwrap().push(then)).expect("nothing runs yet");
        let (sender, receiver) = mpsc::channel();
        let (shared, recorded) = (progress.clone(), ends.clone());
        std::thread::spawn(move || {
            let refused = admit(&shared, move |then| recorded.lock().unwrap().push(then)).is_none();
            sender.send(refused).unwrap();
        });
        let answer = receiver.recv_timeout(Duration::from_secs(5));
        if answer != Ok(true) {
            // Its drop would wait for the lock a stuck admission holds: fail now, not hang.
            std::mem::forget(running);
            panic!("a second admission while one runs must return, refused; got {answer:?}");
        }
        assert!(ends.lock().unwrap().is_empty(), "the refusal ended nothing");
        assert!(admit(&progress, |_| {}).is_none(), "the first operation still runs");
        assert_eq!(progress.lock().unwrap().apply(UpdateEvent::InstallChosen), Then::Nothing);
        drop(running);
        assert_eq!(*ends.lock().unwrap(), vec![Then::Check], "its end starts the check the late choice needs");
        assert!(admit(&progress, |_| {}).is_some());
    }

    /// Sol r1 S3 (F159): going back installs the earlier release once it is downloaded and
    /// verified; a failed download ends that choice as Failed, with no check left waiting, and a
    /// later Update request starts its own check.
    #[test]
    fn going_back_installs_once_downloaded_and_a_failed_download_ends_the_choice() {
        let mut recovered = Progress::new();
        assert!(recovered.begin());
        recovered.apply(UpdateEvent::Found { version: "0.1.7".into(), chosen: true });
        assert_eq!(recovered.apply(downloaded("0.1.7")), Then::Install);

        let mut failed = Progress::new();
        assert!(failed.begin());
        failed.apply(UpdateEvent::Found { version: "0.1.7".into(), chosen: true });
        failed.apply(UpdateEvent::Failed { reason: "offline".into() });
        assert!(matches!(failed.state(), UpdateState::Failed { .. }));
        assert_eq!(failed.end(), Then::Nothing);
        assert_eq!(failed.apply(UpdateEvent::InstallChosen), Then::Check);
    }
}
