#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
LOGIN="${DATAMODEL_LOGIN:?Set DATAMODEL_LOGIN}"
PASSWORD="${DATAMODEL_PASSWORD:?Set DATAMODEL_PASSWORD}"
OUTPUT_FILE="${OUTPUT_FILE:-debug_output/e2e_sample_with_annotations.json}"
WORKERS="${WORKERS:-4}"

python scripts/run_e2e_batch.py \
  --base-url "$BASE_URL" \
  --login "$LOGIN" \
  --password "$PASSWORD" \
  --ids-file scripts/testdata/e2e_ids_sample.txt \
  --output-file "$OUTPUT_FILE" \
  --workers "$WORKERS" \
  --annotation-model "${ANNOTATION_MODEL:-gemini-2.5-pro}" \
  --annotation-guideline-version "${ANNOTATION_GUIDELINE_VERSION:-1.5.8}" \
  --annotation-top-n "${ANNOTATION_TOP_N:-5}" \
  --annotation-example-limit "${ANNOTATION_EXAMPLE_LIMIT:-10}" \
  --ontology-version "${ONTOLOGY_VERSION:-1.5.8}" \
  --ontology-context-version "${ONTOLOGY_CONTEXT_VERSION:-1.5.8}" \
  --ontology-model-name "${ONTOLOGY_MODEL_NAME:-gemini-2.5-pro}" \
  --ontology-context-mode "${ONTOLOGY_CONTEXT_MODE:-full_ontology}" \
  --ontology-user-input-file scripts/testdata/e2e_user_input.txt \
  --use-only-existing-ontology-terms \
  --include-annotations \
  --persist-debug-output
