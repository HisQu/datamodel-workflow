# Local RDF-store checks

The first target is Apache Jena Fuseki **6.2.0**, downloaded from Apache and
verified against its published SHA-512 checksum. Java 21 or later is required.
The local process binds only to `127.0.0.1:3032`. Its persistent TDB2 data and
download receipt are under the ignored `.local/rdf-stores` directory; no corpus,
credentials, binaries or database files belong in Git.

The committed [Fuseki configuration](../../config/fuseki.ttl) exposes one `dmw`
dataset with these endpoints:

| Endpoint | Purpose |
| --- | --- |
| `/dmw/query` | SPARQL queries |
| `/dmw/data?graph=…` | Named-graph reads and replacement |
| `/dmw/update` | SPARQL updates |
| `/dmw/shacl?graph=…` | Validate the selected stored graph with posted shape bytes |

SHACL is enabled explicitly. Store the reviewed shape revisions in distinct
named graphs, alongside their datamodel release identity. Retrieve the selected
revision and post its RDF bytes to `/shacl?graph=<data-graph-IRI>`. This endpoint
does not automatically select a stored shapes graph or intercept ordinary writes.
DMW's export path must enforce the validation/promotion gate and record exact
shape and data identities. Where the release requires ontology/reference data,
use its declared validation dataset, not a union of all historical graphs.

The local startup command, from `.local/rdf-stores`, is:

```powershell
java -Xmx512m -jar apache-jena-fuseki-6.2.0/fuseki-server.jar --localhost --port=3032 --config=../../config/fuseki.ttl
```

The heap size, port and data-directory working directory belong to local
deployment configuration. Stop the existing process before starting another
against the same TDB2 directory. This disposable loopback service is not a
production access-control configuration.

From the repository root, run:

```powershell
.venv_test/Scripts/python.exe -m pytest -q tests/export --fuseki-endpoint=http://127.0.0.1:3032/dmw
```

The tests create and remove only their own randomly named fixture graphs. They
verify repeated replacement including blank nodes, independently selected shape
revisions, valid/invalid data, and SHACL Core and SPARQL violation reports.
They also demonstrate that ordinary invalid writes succeed: the SHACL endpoint
reports conformance but is not a transactional write guard. Tests skip without an
explicit disposable endpoint. No real extraction release was exported by these
checks, and none of the fixtures establish historical or ontology-design quality.

## QLever target

QLever is also running on loopback `http://127.0.0.1:7032`, in the local container
`dmw-qlever-wp22`. Its exact image is
`adfreiburg/qlever@sha256:007d725e74dbc85425a35f5d6f250c812122d27e4da8715da2e7d1103e1a8406`
(source revision `de5458a53edafbf77cfc204094751c7b7e4cd1f3`). The container is limited
to 1 GiB memory and two CPUs for these small tests.

Its ignored `.local/rdf-stores/qlever` directory contains a tiny synthetic
N-Quads seed, index, persistent updates and a locally generated token. The tested
binary commands inside the image are `qlever-index -i synthetic -f seed.nq -F nq
--no-patterns` and `qlever-server -i synthetic -p 7032 --persist-updates
--no-patterns --log-level WARN --no-metrics-log --no-resource-usage-log`, with the
access token supplied by the local launch script. Never copy the token into a
request URL, committed command or test output. This pinned build logs its token
at INFO level; the local launcher uses WARN and its current logs were checked.

Verified: unauthenticated writes return 403; authenticated Graph Store replacements
do not duplicate blank-node structures; SPARQL Update and named-graph SELECT work;
updates survive both restart and container recreation with the same mounted index.
Only synthetic data was used. These are protocol checks, not a completed DMW export
adapter or accepted research-data release.

QLever can reuse the standard exporter where this evidence applies. SHACL checking
remains DMW-owned unless a tested store validator is available. The OWL-RS
evaluation is owned by the other agent.

References: [Apache Jena SHACL integration](https://jena.apache.org/documentation/shacl/),
[Fuseki endpoint configuration](https://jena.apache.org/documentation/fuseki2/fuseki-config-endpoint),
[Apache releases](https://jena.apache.org/download/),
[QLever update configuration](https://docs.qlever.dev/update/).
