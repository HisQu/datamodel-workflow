# api/

The typed client of the DMW server: HTTP and WebSocket plumbing in `http/`, response decoders, and one file per resource. `content/` is module B, `threads/` module C and `knowledgeData/` module D; accounts, connectors and health sit at the top. `generated/` holds the OpenAPI types.
