"""The connector protocol `dmw-connector/1`: the Pydantic models every message is checked
against, their JSON Schema export, and frame decoding (connector-protocol.md, ADR-0011).

The models are the single source of truth. `dmw-export-schemas` writes them to
`schema/connector-protocol/`; the connector generates its types from there, and the
hand-written examples in `schema/connector-protocol/examples/` are the shared contract
tests of both sides.
"""
