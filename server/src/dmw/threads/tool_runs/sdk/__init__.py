"""The tool SDK's files, which the server sends with every tool run for the connector to put into
the run folder, and `tool-sdk.lock.toml`, which records each version's bytes. The files run in a
tool's own interpreter: nothing here imports the server, and the server never imports them."""
