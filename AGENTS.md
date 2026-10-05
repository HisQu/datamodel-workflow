# Agent instructions

## Privacy and diagnostic access

- Never access, search, collect or expose personal data. Existing sign-ins or
  browser permissions do not authorize access to personal content.
- Browser work is limited to the explicitly identified DMW demo/test application
  and fictional or explicitly sanitized fixtures. Do not inspect unrelated tabs,
  browser history, bookmarks, saved passwords, personal accounts or real profiles.
- Inspect application source, schemas, configuration names and redacted technical
  diagnostics when needed to diagnose the application. Do not dump raw logs,
  network traffic, request bodies, authentication headers or browser storage.
- Do not read secret files, API keys, private keys, session cookies or tokens.
  A configuration check may report whether a required value is present, without
  retrieving or displaying its value. Use only the documented fictional demo login.
- Database work is limited to the designated disposable demo/test databases and
  fictional fixtures. Never access the server database, the original checkout's
  database, real user records or personal threads.
- Keep screenshots, recordings and reports limited to verified fictional demo
  content. If personal data appears incidentally, stop inspecting that surface;
  do not copy, retain or repeat it. Use a sanitized fixture instead.
- These are agent conduct rules, not a claim that browser permissions or
  application access controls have been changed.

## Delegation

- Start subagents with the `t3-agents` MCP server's `spawn_agent`, so their threads
  are visible in T3. Use `agent_status`, `agent_read` and `agent_send` to oversee
  them. Do not start in-process subagents.
- Include these privacy boundaries in every handoff. Follow the current work
  order's checkout, ownership and commit rules; do not create new worktrees.
