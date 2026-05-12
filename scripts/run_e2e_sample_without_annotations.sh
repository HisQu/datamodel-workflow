#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
LOGIN="${DATAMODEL_LOGIN:?Set DATAMODEL_LOGIN}"
PASSWORD="${DATAMODEL_PASSWORD:?Set DATAMODEL_PASSWORD}"
OUTPUT_FILE="${OUTPUT_FILE:-debug_output/e2e_sample_without_annotations.json}"
WORKERS="${WORKERS:-3}"

python scripts/run_e2e_batch.py \
  --base-url "$BASE_URL" \
  --login "$LOGIN" \
  --password "$PASSWORD" \
  --ids-file scripts/testdata/e2e_ids_no_annotations_sample.txt \
  --output-file "$OUTPUT_FILE" \
  --workers "$WORKERS" \
  --ontology-version "${ONTOLOGY_VERSION:-1.5.8}" \
  --ontology-context-version "${ONTOLOGY_CONTEXT_VERSION:-1.5.8}" \
  --ontology-model-name "${ONTOLOGY_MODEL_NAME:-gemini-2.5-pro}" \
  --ontology-context-mode "${ONTOLOGY_CONTEXT_MODE:-full_ontology}" \
  --ontology-user-input-file scripts/testdata/e2e_user_input.txt \
  --use-only-existing-ontology-terms \
  --no-include-annotations \
  --persist-debug-output
