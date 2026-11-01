#!/bin/sh
set -eu

# Docker secrets are files, not application environment variables. The MongoDB
# URI is read here only for the backend process and overrides any local .env
# development value when the BYOK compose overlay is active.
if [ -n "${MONGO_URI_FILE:-}" ]; then
  export MONGO_URI="$(cat "$MONGO_URI_FILE")"
fi

exec "$@"
