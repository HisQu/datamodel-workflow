# Changelog

All notable changes to `datamodel-workflow` will be documented in this file.

## Contents

1. [[Unreleased]](#unreleased)
2. [[1.1.3] - 2026-07-28](#113---2026-07-28)
3. [[1.1.2] - 2026-07-28](#112---2026-07-28)

## [Unreleased]

### 🔨 Fixed

- Classified the OPA predictive-budget error "Prompt and safety margin exhaust
  the model context window" as the terminal
  `model_context_window_exceeded` response. DMW now exposes it as
  non-retryable instead of repeating an unchanged ontology request.

## [1.1.3] - 2026-07-28

### 🔨 Fixed

- Updated the frozen OPA dependency from v2.1.1 to v2.1.2. Empty Stage-2
  responses caused by a provider output-length stop now retain their finish
  reason and generation budget, and DMW treats the failure as terminal instead
  of repeating both ontology-generation stages.

## [1.1.2] - 2026-07-28

### 🔒 Security

- Updated the frozen MongoDBAPI dependency from v1.0.1 to v1.0.2. The patched
  connector no longer logs credentialed MongoDB URIs or repeats provider
  exception messages that may contain those credentials.
