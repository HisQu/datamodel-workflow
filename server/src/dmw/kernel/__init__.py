"""Shared kernel: configuration, the error model, identifiers and version references,
state machines, structured logging, the persistence port and the one owner of the child
processes the server keeps alive (`child_processes.py`).

The kernel holds no data and imports no module. Every module may import it.
"""
