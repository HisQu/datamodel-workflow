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
    use std::path::Path;
    use std::process::{Child, Command, Stdio};
    use std::time::{Duration, Instant};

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
}
