# runtime/

`runConnector`, which wires every part into the running process, the single-instance lock, and the running connector's record of its own hub connection.

Connected is said in one place, `connectionOutcome` in `connectionFact.ts`: only a
`connection.json` written by the process that holds the server's lock, for the connector ID of
the pairing that counts (`identity/readLocalPairing`), with its hub `ready`. A service or a
process that runs is never a connection. `status --wait-connected` reads it until it decides or
its deadline passes; the install script's last step is that command (C1-F4).
