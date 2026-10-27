// mongod's counters every SAMPLE_MILLISECONDS, one JSON line each, over this one connection
// (scripts/gate_runner/watch.py). Counts and bytes only: no documents, no query text. A field
// this mongod lacks is null, never zero.
const SAMPLE_MILLISECONDS = 5000;

function number(value) {
  if (value === undefined || value === null) return null;
  if (typeof value === "number") return value;
  if (typeof value.toNumber === "function") return value.toNumber();
  const plain = value.valueOf();
  return typeof plain === "number" ? plain : null;
}

function at(object, path) {
  return path.split(".").reduce((part, key) => (part == null ? undefined : part[key]), object);
}

function scalars(section) {
  const values = {};
  for (const [key, value] of Object.entries(section || {})) {
    const converted = number(value);
    if (converted !== null) values[key] = converted;
  }
  return values;
}

const FIELDS = {
  allocated_bytes: "tcmalloc.generic.current_allocated_bytes",
  heap_bytes: "tcmalloc.generic.heap_size",
  allocator_free_bytes: "tcmalloc.tcmalloc_derived.total_free_bytes",
  pageheap_free_bytes: "tcmalloc.tcmalloc.pageheap_free_bytes",
  pageheap_unmapped_bytes: "tcmalloc.tcmalloc.pageheap_unmapped_bytes",
  cache_bytes: "wiredTiger.cache.bytes currently in the cache",
  cache_maximum_bytes: "wiredTiger.cache.maximum bytes configured",
  cache_dirty_bytes: "wiredTiger.cache.tracked dirty bytes in the cache",
  data_handles: "wiredTiger.data-handle.connection data handles currently active",
  sessions_open: "wiredTiger.session.open session count",
  drop_pending_idents: "storageEngine.dropPendingIdents",
  connections_current: "connections.current",
  connections_active: "connections.active",
  connections_created: "connections.totalCreated",
  cursors_open: "metrics.cursor.open.total",
  transactions_open: "transactions.currentOpen",
  transactions_inactive: "transactions.currentInactive",
  index_builder_bytes: "indexBulkBuilder.memUsage",
  resident_mib: "mem.resident",
};

function sample() {
  const status = db.adminCommand({ serverStatus: 1, tcmalloc: 2 });
  const line = { at: new Date().toISOString() };
  for (const [name, path] of Object.entries(FIELDS)) line[name] = number(at(status, path));
  line.catalog = scalars(status.catalogStats);
  const databases = db.adminCommand({ listDatabases: 1 });
  line.databases = databases.databases.length;
  line.databases_size_bytes = number(databases.totalSize);
  const oplog = db.getSiblingDB("local").runCommand({ collStats: "oplog.rs" });
  line.oplog_bytes = oplog.ok ? number(oplog.size) : null;
  line.oplog_storage_bytes = oplog.ok ? number(oplog.storageSize) : null;
  return line;
}

const settings = db.adminCommand({ getParameter: 1, minSnapshotHistoryWindowInSeconds: 1 });
print(
  JSON.stringify({
    version: db.version(),
    allocator: at(db.adminCommand({ serverStatus: 1, tcmalloc: 1 }), "tcmalloc.usingPerCPUCaches"),
    min_snapshot_history_window_seconds: number(settings.minSnapshotHistoryWindowInSeconds),
  }),
);
for (;;) {
  try {
    print(JSON.stringify(sample()));
  } catch (error) {
    print(JSON.stringify({ at: new Date().toISOString(), error: String(error.codeName || error.name) }));
  }
  sleep(SAMPLE_MILLISECONDS);
}
