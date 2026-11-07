//! The live processes of a process tree, by image name and process ID, for the tray's test trace
//! (`DMW_TRAY_TRACE`): what still runs when a short connector command meets its deadline (C1-P6).
//! Windows lists them from a process snapshot; elsewhere there is nothing to list.

/// One live process: its ID and the name of its program file.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct LiveProcess {
    pub id: u32,
    pub image: String,
}

/// The process `root`, if it still runs, then every live process it started, and theirs. A
/// parent's ID given out again could add a stranger's process; the trace is a diagnosis, not a decision.
pub fn tree_of(root: u32) -> Vec<LiveProcess> {
    let all = snapshot();
    let mut tree: Vec<LiveProcess> = all.iter().filter(|(process, _)| process.id == root).map(|(process, _)| process.clone()).collect();
    let mut parents = vec![root];
    while let Some(parent) = parents.pop() {
        for (process, parent_id) in &all {
            if *parent_id == parent && process.id != root && !tree.iter().any(|known| known.id == process.id) {
                tree.push(process.clone());
                parents.push(process.id);
            }
        }
    }
    tree
}

/// The tree in a trace line's words: "dmw-connector.exe 1234, codex.exe 2345", or "none".
pub fn describe(tree: &[LiveProcess]) -> String {
    if tree.is_empty() {
        return "none".into();
    }
    tree.iter().map(|process| format!("{} {}", process.image, process.id)).collect::<Vec<_>>().join(", ")
}

/// Every process with its parent's ID.
#[cfg(windows)]
fn snapshot() -> Vec<(LiveProcess, u32)> {
    use windows_sys::Win32::Foundation::{CloseHandle, INVALID_HANDLE_VALUE};
    use windows_sys::Win32::System::Diagnostics::ToolHelp::{CreateToolhelp32Snapshot, Process32FirstW, Process32NextW, PROCESSENTRY32W, TH32CS_SNAPPROCESS};

    // SAFETY: a snapshot handle checked for failure, entries read with their size set, the handle closed once.
    unsafe {
        let snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snapshot == INVALID_HANDLE_VALUE {
            return vec![];
        }
        let mut processes = vec![];
        let mut entry: PROCESSENTRY32W = std::mem::zeroed();
        entry.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        let mut found = Process32FirstW(snapshot, &mut entry) != 0;
        while found {
            let length = entry.szExeFile.iter().position(|&unit| unit == 0).unwrap_or(entry.szExeFile.len());
            let image = String::from_utf16_lossy(&entry.szExeFile[..length]);
            processes.push((LiveProcess { id: entry.th32ProcessID, image }, entry.th32ParentProcessID));
            found = Process32NextW(snapshot, &mut entry) != 0;
        }
        CloseHandle(snapshot);
        processes
    }
}

#[cfg(not(windows))]
fn snapshot() -> Vec<(LiveProcess, u32)> {
    vec![]
}

#[cfg(test)]
mod tests {
    use super::*;

    // Spec (lead, 7 Nov 17:02): at a deadline the trace names the image and ID of each live process
    // of the command's tree, the command's own first while it runs.
    #[test]
    fn names_a_running_process_and_the_processes_it_started() {
        let mut child = std::process::Command::new(if cfg!(windows) { "cmd" } else { "sleep" })
            .args(if cfg!(windows) { vec!["/c", "ping", "-n", "30", "127.0.0.1"] } else { vec!["30"] })
            .stdout(std::process::Stdio::null())
            .spawn()
            .unwrap();
        let tree = tree_of(std::process::id());
        let _ = child.kill();
        let _ = child.wait();
        if cfg!(windows) {
            assert_eq!(tree.first().map(|process| process.id), Some(std::process::id()));
            assert!(tree.iter().any(|process| process.id == child.id() && process.image.eq_ignore_ascii_case("cmd.exe")), "{tree:?}");
        }
        assert_eq!(describe(&[]), "none");
        assert_eq!(describe(&[LiveProcess { id: 7, image: "dmw-connector.exe".into() }]), "dmw-connector.exe 7");
    }
}
