//! Ending a process the tray started with every process it started in turn (#294): Windows
//! keeps a killed process's children running, so ending the connector alone would leave its
//! agents behind. The connector's own end stops them first (connector/src/runtime/boundedEnd.ts);
//! this is the tray's last resort. The installer's counterpart for processes no tray owns any
//! more is `windows/stop-installed.ps1`.

/// Windows: `taskkill /T /F`, which finds the tree by its parent links, so only while its root
/// still runs. Elsewhere nothing is done. Whether the tree ended.
pub fn end_tree(process_id: u32) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        std::process::Command::new(system_program("taskkill.exe"))
            .args(["/PID", &process_id.to_string(), "/T", "/F"])
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .creation_flags(CREATE_NO_WINDOW)
            .status()
            .is_ok_and(|status| status.success())
    }
    #[cfg(not(windows))]
    {
        let _ = process_id;
        false
    }
}

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// A program of Windows itself, by its full path, so no folder on `PATH` can stand in for it.
#[cfg(windows)]
fn system_program(name: &str) -> std::path::PathBuf {
    let root = std::env::var_os("SystemRoot").unwrap_or_else(|| r"C:\Windows".into());
    std::path::Path::new(&root).join("System32").join(name)
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;
    use std::os::windows::process::CommandExt;
    use std::path::{Path, PathBuf};
    use std::process::{Child, Command, Stdio};
    use std::time::{Duration, Instant};

    /// A folder of this test's own, removed when it ends.
    struct OwnFolder(PathBuf);

    impl OwnFolder {
        fn new() -> Self {
            let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().subsec_nanos();
            let folder = std::env::temp_dir().join(format!("dmw-tray-test-{}-{nanos}", std::process::id()));
            std::fs::create_dir(&folder).unwrap();
            Self(folder)
        }
    }

    impl Drop for OwnFolder {
        fn drop(&mut self) {
            // A program that just ended may hold its file a moment longer.
            for _ in 0..50 {
                if std::fs::remove_dir_all(&self.0).is_ok() {
                    return;
                }
                std::thread::sleep(Duration::from_millis(100));
            }
        }
    }

    fn start(program: &Path, arguments: &str) -> Child {
        Command::new(program).raw_arg(arguments).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).creation_flags(CREATE_NO_WINDOW).spawn().unwrap()
    }

    fn powershell() -> Command {
        let mut command = Command::new(system_program(r"WindowsPowerShell\v1.0\powershell.exe"));
        command.args(["-NoProfile", "-NonInteractive"]).creation_flags(CREATE_NO_WINDOW);
        command
    }

    /// The processes `parent` started that run the program `name`.
    fn children_of(parent: u32, name: &str) -> Vec<u32> {
        let query = format!("(Get-CimInstance Win32_Process -Filter \"ParentProcessId = {parent} AND Name = '{name}'\").ProcessId");
        let output = powershell().args(["-Command", &query]).output().unwrap();
        String::from_utf8_lossy(&output.stdout).lines().filter_map(|line| line.trim().parse().ok()).collect()
    }

    fn runs(process_id: u32) -> bool {
        let query = format!("Get-Process -Id {process_id} -ErrorAction SilentlyContinue | ForEach-Object Id");
        let output = powershell().args(["-Command", &query]).output().unwrap();
        !String::from_utf8_lossy(&output.stdout).trim().is_empty()
    }

    fn within<T>(limit: Duration, mut found: impl FnMut() -> Option<T>) -> Option<T> {
        let start = Instant::now();
        loop {
            if let Some(value) = found() {
                return Some(value);
            }
            if start.elapsed() > limit {
                return None;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
    }

    fn ended(child: &mut Child) -> bool {
        within(Duration::from_secs(10), || child.try_wait().unwrap()).is_some()
    }

    /// #294: Quit's last resort ends what the connector started too, not the connector alone.
    #[test]
    fn ending_a_process_ends_every_process_it_started() {
        let mut parent = start(&system_program("cmd.exe"), "/d /c ping -n 60 127.0.0.1 >nul");
        let started = within(Duration::from_secs(10), || children_of(parent.id(), "PING.EXE").first().copied()).expect("cmd started no ping");

        assert!(end_tree(parent.id()));

        assert!(ended(&mut parent));
        assert!(within(Duration::from_secs(10), || (!runs(started)).then_some(())).is_some(), "the started process {started} still runs");
    }

    /// #294: before the installer replaces or removes the files, every process of this
    /// installation ends, the tray's connector and one left over from an earlier tray included,
    /// and a connector of another installation runs on. Stand-ins: copies of `cmd.exe` and
    /// `ping.exe` under the installed names.
    #[test]
    fn the_installer_ends_this_installations_processes_and_no_other() {
        let folder = OwnFolder::new();
        let installed = folder.0.join("installed with space");
        let elsewhere = folder.0.join("elsewhere");
        for (to, program) in [(&installed, "dmw-connector-tray.exe"), (&installed, "dmw-connector.exe"), (&elsewhere, "dmw-connector.exe")] {
            std::fs::create_dir_all(to).unwrap();
            let original = if program.ends_with("tray.exe") { "cmd.exe" } else { "PING.EXE" };
            std::fs::copy(system_program(original), to.join(program)).unwrap();
        }
        let connector = installed.join("dmw-connector.exe");
        let mut tray = start(&installed.join("dmw-connector-tray.exe"), &format!("/d /s /c \"\"{}\" -n 60 127.0.0.1 >nul\"", connector.display()));
        let mut left_over = start(&connector, "-n 60 127.0.0.1");
        let mut other = start(&elsewhere.join("dmw-connector.exe"), "-n 60 127.0.0.1");
        let trays_connector = within(Duration::from_secs(10), || children_of(tray.id(), "dmw-connector.exe").first().copied()).expect("the tray started no connector");

        let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("windows").join("stop-installed.ps1");
        let status = powershell().args(["-ExecutionPolicy", "Bypass", "-File"]).arg(&script).arg("-InstallDir").arg(&installed).args(["-GraceSeconds", "1"]).status().unwrap();

        assert!(status.success());
        assert!(ended(&mut tray), "the tray still runs");
        assert!(ended(&mut left_over), "the left-over connector still runs");
        assert!(within(Duration::from_secs(10), || (!runs(trays_connector)).then_some(())).is_some(), "the tray's connector still runs");
        assert!(other.try_wait().unwrap().is_none(), "another installation's connector ended");
        other.kill().unwrap();
        other.wait().unwrap();
    }
}
