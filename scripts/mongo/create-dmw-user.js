// Creates DMW's own MongoDB user, with readWrite on the DMW database only (security review
// H-3). The mongo image runs this once, when it initialises an empty volume, as the root
// user from MONGO_INITDB_ROOT_*; compose.yaml mounts it. `just configure-local docker`
// writes every value to .local/dmw/mongo.env; none is ever printed or committed.
const database = process.env.MONGO_DMW_DATABASE;
db.getSiblingDB(database).createUser({
  user: process.env.MONGO_DMW_USERNAME,
  pwd: process.env.MONGO_DMW_PASSWORD,
  roles: [{ role: "readWrite", db: database }],
});
