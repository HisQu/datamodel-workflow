// compose.yaml's mongo-setup: reads mongo.env from its read-only mount, authenticates as the
// root user inside this mongosh session, then runs scripts/mongo/replica-set.js with the
// passwords it needs. No secret is on the command line or in the container's configuration,
// so neither process listings nor `docker inspect` show one.
const SECRETS_FILE = "/run/secrets/mongo.env";

for (const line of require("fs").readFileSync(SECRETS_FILE, "utf8").split("\n")) {
  const match = /^([A-Z][A-Z0-9_]*)=(.*)$/.exec(line.trim());
  if (match) {
    process.env[match[1]] = match[2];
  }
}
db.getSiblingDB("admin").auth(
  process.env.MONGO_INITDB_ROOT_USERNAME,
  process.env.MONGO_INITDB_ROOT_PASSWORD,
);
load("/setup/replica-set.js");
