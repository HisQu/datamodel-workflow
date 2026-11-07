# cli/

The `dmw-connector` command line: argument parsing, one file per command, and terminal output.

`status --wait-connected <seconds>` (whole seconds, 1 to 600) prints one line and exits 0 when
this PC's running connector says it is connected, 1 when the pairing doesn't count (pair
again), 3 when no connection is confirmed within the time; 2, as every command, for a usage or
keychain error. The install script waits on it after starting its service.
