# storage/

Atomic file writes, safe removal of the connector's own files and folders (never through a link),
and the one lock between processes that the operating system releases when its holder ends
(`exclusiveLock.ts`).
