"""What the server sends with a tool run besides the tool itself: the tool SDK, versioned with
the server, and the `request.json` that SDK reads. One owner for both sides of that format, so a
new SDK helper or request field needs no connector release (Johannes, 3 Nov 2026: "The connector
needs to be agnostic for any tooling")."""
