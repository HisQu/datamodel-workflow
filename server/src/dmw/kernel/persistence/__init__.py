"""The persistence port: the app-record database connection, behind a small interface.

Callers depend on `DatabaseConnection` from `dmw.kernel.persistence.ports`. The MongoDB
adapter in `dmw.kernel.persistence.mongo` is the only code that imports the driver, so the
driver can be swapped by replacing that adapter (NFR-12).
"""
