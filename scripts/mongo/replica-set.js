// Prepares a DMW mongod for MongoDB Search, on a new volume and on an existing one alike, and
// is safe to run again: it initiates the single-node replica set mongot syncs from, waits until
// the member is primary, and creates or updates mongot's user. With MONGO_DMW_USERNAME set
// (compose.yaml), it also creates or updates DMW's own user, with readWrite on the DMW database
// only (security review H-3). compose.yaml's mongo-setup runs it as the root user;
// scripts/mongo_search.py runs it for Path A, the gate and the verify database.
// Every password comes from the environment; none is printed or committed.
const MONGOT_USERNAME = "mongot"; // scripts/mongo/mongot.yml: syncSource.replicaSet.scramAuth
const MEMBER_HOST = "mongo:27017"; // the member's name on the stack's network, as mongot reaches it
const PRIMARY_TIMEOUT_MS = 60000;
const NOT_YET_INITIALIZED = 94;

const admin = db.getSiblingDB("admin");

function upsertUser(database, username, password, roles) {
  if (!password) {
    throw new Error(`No password for the MongoDB user ${username} in the environment.`);
  }
  if (database.getUser(username) === null) {
    database.createUser({ user: username, pwd: password, roles: roles });
  } else {
    database.updateUser(username, { pwd: password, roles: roles });
  }
}

try {
  admin.runCommand({ replSetGetStatus: 1 });
} catch (error) {
  // mongosh throws a failed command; only "not yet initialized" is expected here.
  if (error.code !== NOT_YET_INITIALIZED) {
    throw error;
  }
  // `--replSet` on the command line, `replSetName` in a configuration file.
  const replication = admin.runCommand({ getCmdLineOpts: 1 }).parsed.replication;
  const replicaSet = replication.replSet ?? replication.replSetName;
  rs.initiate({ _id: replicaSet, members: [{ _id: 0, host: MEMBER_HOST }] });
}

const deadline = Date.now() + PRIMARY_TIMEOUT_MS;
while (!admin.runCommand({ hello: 1 }).isWritablePrimary) {
  if (Date.now() > deadline) {
    throw new Error(`mongod did not become primary within ${PRIMARY_TIMEOUT_MS / 1000} s.`);
  }
  sleep(500);
}

upsertUser(admin, MONGOT_USERNAME, process.env.MONGOT_PASSWORD, [
  { role: "searchCoordinator", db: "admin" },
]);
if (process.env.MONGO_DMW_USERNAME) {
  const database = process.env.MONGO_DMW_DATABASE;
  upsertUser(
    db.getSiblingDB(database),
    process.env.MONGO_DMW_USERNAME,
    process.env.MONGO_DMW_PASSWORD,
    [{ role: "readWrite", db: database }],
  );
}
print("replica set ready");
