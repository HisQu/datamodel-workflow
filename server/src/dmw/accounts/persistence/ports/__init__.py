"""Ports for the app records of accounts and projects: named operations with A's domain
records in and out. How a store encodes them is its adapter's business (`../*.py` over
MongoDB). A uniqueness the store keeps (an email, a first administrator, one membership)
comes back as a named outcome, never as the store's own result."""
