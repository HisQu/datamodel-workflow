# packaged/

The connector as one executable (F47, plan CI-4.1, CI-4.2): how it starts itself again for an
adapter, a Node tool or the MCP bridge, and the files it carries inside (tool SDKs, the keyring
add-on, the adapters, the versions file and the reviewed first-party wheels). In development the same calls use the
source tree. What it doesn't carry, it downloads when needed, each archive checked against its pin before it is
unpacked (`pinnedDownloads.ts`, plan CI-5): the bundled agent programs and uv.
