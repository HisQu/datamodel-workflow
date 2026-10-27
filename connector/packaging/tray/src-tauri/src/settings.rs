//! The tray's own settings, in `tray-settings.json` in its configuration folder: the one owner
//! of what the tray remembers. The connector's settings stay in the connector's `connector.toml`.

use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager};

use crate::update_state::DEFAULT_CHECK_INTERVAL;

/// Below this an update check would only load the server.
const SHORTEST_UPDATE_CHECK: Duration = Duration::from_secs(60);

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(default)]
pub struct TraySettings {
    /// How often the tray asks for a newer connector release while online (`updates.rs`).
    pub update_check_interval_seconds: u64,
    /// Install a downloaded update by itself when no turn runs. Off until Johannes approves
    /// that policy (provider-updates report, 27 Oct); until then the person chooses Install.
    pub install_when_idle: bool,
    /// The last version whose connector ran; the recovery route offers it (`update_state.rs`).
    pub last_working_version: Option<String>,
    /// The server that version ran with: where the recovery route fetches it from.
    pub last_server: Option<String>,
    /// The person chose "Start at sign-in" on or off; until then the first run turns it on (F47).
    pub start_at_sign_in_chosen: bool,
}

impl Default for TraySettings {
    fn default() -> Self {
        Self {
            update_check_interval_seconds: DEFAULT_CHECK_INTERVAL.as_secs(),
            install_when_idle: false,
            last_working_version: None,
            last_server: None,
            start_at_sign_in_chosen: false,
        }
    }
}

impl TraySettings {
    pub fn update_check_interval(&self) -> Duration {
        Duration::from_secs(self.update_check_interval_seconds).max(SHORTEST_UPDATE_CHECK)
    }
}

fn settings_file(app: &AppHandle) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|folder| folder.join("tray-settings.json"))
}

/// The settings, or the defaults when the file is missing or unreadable.
pub fn load(app: &AppHandle) -> TraySettings {
    settings_file(app).map(|file| read(&file)).unwrap_or_default()
}

/// Changes the settings and writes them at once.
pub fn change(app: &AppHandle, apply: impl FnOnce(&mut TraySettings)) {
    let mut settings = load(app);
    apply(&mut settings);
    if let Some(file) = settings_file(app) {
        write(&file, &settings);
    }
}

fn read(file: &Path) -> TraySettings {
    std::fs::read_to_string(file).ok().and_then(|text| serde_json::from_str(&text).ok()).unwrap_or_default()
}

fn write(file: &Path, settings: &TraySettings) {
    if let (Some(folder), Ok(text)) = (file.parent(), serde_json::to_string_pretty(settings)) {
        let partial = file.with_extension("json.partial");
        let _ = std::fs::create_dir_all(folder).and_then(|()| std::fs::write(&partial, text)).and_then(|()| std::fs::rename(&partial, file));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn defaults_to_four_minutes_without_installing_alone_and_keeps_what_was_set() {
        let folder = std::env::temp_dir().join(format!("dmw-tray-settings-{}", std::process::id()));
        let file = folder.join("tray-settings.json");
        assert_eq!(read(&file), TraySettings::default());
        assert_eq!(TraySettings::default().update_check_interval(), Duration::from_secs(240));
        assert!(!TraySettings::default().install_when_idle);

        write(&file, &TraySettings { update_check_interval_seconds: 1, last_working_version: Some("0.1.0".into()), ..TraySettings::default() });
        let read_back = read(&file);
        assert_eq!(read_back.last_working_version.as_deref(), Some("0.1.0"));
        assert_eq!(read_back.update_check_interval(), Duration::from_secs(60));
        std::fs::write(&file, r#"{"update_check_interval_seconds": 900}"#).unwrap();
        assert_eq!(read(&file), TraySettings { update_check_interval_seconds: 900, ..TraySettings::default() });
        let _ = std::fs::remove_dir_all(folder);
    }
}
