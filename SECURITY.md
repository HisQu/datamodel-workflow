# Security

## Reporting a problem

Please do not open a public issue for a security problem. Report it privately through
**Security → Report a vulnerability** on this repository
(<https://github.com/HisQu/datamodel-workflow/security/advisories/new>). Say which commit or
release you looked at, what an attacker can do, and how to reproduce it with fictional data.
The maintainers answer there.

## Which versions are covered

The `main` branch and the latest 2.x release. The first version of DMW (branch `v1`) is no
longer maintained.

## What DMW relies on

The README's [Security](README.md#security) section lists what a hosted DMW relies on:
reviewed tools only, logins that back off, a database without a host port, projects kept
apart, and the response headers. Two limits are stated there and in the specifications:
agents and tools run on the user's own machine without a sandbox of the operating system
([docs/components/connector.md](docs/components/connector.md), CN-8), and a server may hold
API keys of its administrators only when its key store is switched on
([docs/adr/0023-server-side-api-key-routes.md](docs/adr/0023-server-side-api-key-routes.md)).
