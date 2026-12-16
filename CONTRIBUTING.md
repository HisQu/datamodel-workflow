# Contributing to DMW

DMW is developed at Friedrich Schiller University Jena within the HisQu project. Questions,
bug reports and proposals from outside are welcome.

## Questions and bug reports

Open an [issue](https://github.com/HisQu/datamodel-workflow/issues), in English or German.
For a bug, say what you did, what you expected and what happened, and name the commit or
release. Use fictional data in examples and screenshots. A security problem does not go
into an issue: see [SECURITY.md](SECURITY.md).

## Changes

1. For anything larger than a fix, open an issue first, so that the design can be agreed
   before code is written. The design is in [docs/](docs/README.md): requirements,
   architecture, one specification for each component, and decision records in
   [docs/adr/](docs/adr/README.md).
2. Fork the repository, branch from `main`, and open a pull request against `main`.
3. Run `just check` before you open it ([README](README.md#check-your-changes-just-check)).
   The server's MongoDB tests need a disposable database; the README says how.
4. Keep a pull request to one subject, with tests for the behaviour it changes.

A change to the process ontology (`dmw-process.ttl`) or to the terms vocabulary
(`dmw-terms.ttl`) follows the release rules in
[docs/components/ontology-releases.md](docs/components/ontology-releases.md): released
terms keep their meaning, and a renamed, removed or redefined term makes the next release a
major one.

## Licence of contributions

By contributing you agree that your contribution is published under the licences of this
repository: code under the MIT License, the ontologies, DMW's own seed data and the
documentation under CC BY 4.0 ([README](README.md#licence)).

## How this repository is developed

Most of the code is written by coding agents under the direction of the maintainers, who
review and accept it. `AGENTS.md` and `.claude/` hold the agents' working rules. They also
describe the checks every change passes, whoever wrote it.
