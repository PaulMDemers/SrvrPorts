// The headless protocol uses ordinary blocking files. Preserve the upstream
// reader thread, message framing, wait result and early cancellation paths.
use std::{
    ffi::{CString, OsString, c_char},
    fs::File,
    io,
    os::{fd::FromRawFd, unix::{ffi::OsStrExt, process::ExitStatusExt}},
    path::Path,
    process::ExitStatus,
    ptr,
};

unsafe extern "C" {
    fn srv_spawn_linter(argv: *const *const c_char, ends: *mut i32, pid: *mut i64) -> i32;
    fn srv_wait_linter(pid: i64, status: *mut i32) -> i32;
    fn srv_kill_linter(pid: i64) -> i32;
}

pub(super) struct Child {
    pid: i64,
    status: Option<ExitStatus>,
    pub(super) stdin: Option<File>,
    pub(super) stdout: Option<File>,
}

fn check(error: i32) -> io::Result<()> {
    if error == 0 { Ok(()) } else { Err(io::Error::from_raw_os_error(error)) }
}

impl Child {
    pub(super) fn spawn(path: &Path, args: &[OsString]) -> io::Result<Self> {
        let strings = std::iter::once(path.as_os_str()).chain(args.iter().map(OsString::as_os_str))
            .map(|s| CString::new(s.as_bytes())).collect::<Result<Vec<_>, _>>()?;
        let mut argv: Vec<_> = strings.iter().map(|s| s.as_ptr()).collect();
        argv.push(ptr::null());
        let mut ends = [-1; 2];
        let mut pid = 0;
        // SAFETY: strings outlive the synchronous spawn. A successful call
        // transfers ownership of the two parent-side pipe descriptors.
        unsafe {
            check(srv_spawn_linter(argv.as_ptr(), ends.as_mut_ptr(), &raw mut pid))?;
            Ok(Self {
                pid, status: None,
                stdin: Some(File::from_raw_fd(ends[0])),
                stdout: Some(File::from_raw_fd(ends[1])),
            })
        }
    }

    pub(super) fn kill(&self) -> io::Result<()> {
        if self.status.is_some() { return Ok(()); }
        // SAFETY: only address our own unreaped child.
        check(unsafe { srv_kill_linter(self.pid) })
    }

    pub(super) fn wait(&mut self) -> io::Result<ExitStatus> {
        if let Some(status) = self.status { return Ok(status); }
        drop(self.stdin.take());
        let mut raw = 0;
        // SAFETY: raw is writable and waitpid uses the POSIX status encoding.
        check(unsafe { srv_wait_linter(self.pid, &raw mut raw) })?;
        let status = ExitStatus::from_raw(raw);
        self.status = Some(status);
        Ok(status)
    }
}

impl Drop for Child {
    fn drop(&mut self) {
        // Also reap on failure to serialize or send the headless payload.
        if self.status.is_none() {
            let _ = self.kill();
            let _ = self.wait();
        }
    }
}
