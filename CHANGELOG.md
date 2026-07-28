# Changelog

All notable changes to `datamodel-workflow` will be documented in this file.

## Contents

1. [[Unreleased]](#unreleased)
2. [[1.1.2] - 2026-07-28](#112---2026-07-28)

## [Unreleased]

## [1.1.2] - 2026-07-28

### 🔒 Security

- Updated the frozen MongoDBAPI dependency from v1.0.1 to v1.0.2. The patched
  connector no longer logs credentialed MongoDB URIs or repeats provider
  exception messages that may contain those credentials.
