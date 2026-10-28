# Server keys

Server keys let people work from the browser, without a connector on their PC: their agents
run on API keys the server holds. Only the people a project names may use them, and each
key has a monthly budget. Administrators set this up in **Administration › Server keys**.

## Add a key {#add-a-key}

1. Open **Administration › Server keys** and fill in **Add key**: a route name, the
   provider and the API key.
2. Give the key a budget in calls and tokens per month, or leave a field empty for no
   limit. DMW counts each turn against it and refuses a turn once the budget is used up.
3. Press **Add key**. DMW checks the key with the provider before it stores it, encrypted.
   It is never shown again; only its last four characters are.

Use a key of its own for DMW, and set a spend limit for it at the provider as well. Revoking
a key in DMW deletes DMW's copy; revoke it at the provider too.

If the page says server keys are off, the server has no key-encryption key yet: whoever runs
the server sets `[vault] key_encryption_key_file` in its configuration.

## Who may use them {#who-may-use-them}

A project decides who runs on the server's keys there:

1. In the project's **Settings › Groups**, create a group, such as "Server key users", and
   add the people.
2. In **Settings › Rules**, tick that group under **Who may use the server's API keys**.

Each of them gets a **DMW server** among their connectors and can put Threads live on it.
Everyone else runs on their own PC's connector. In a shared Thread, each person's messages
run as their own: a participant outside the group waits for their own connector.

## See the spend at the providers {#provider-spend}

**Spend at the providers** shows what the providers count this month, beside DMW's own count
per key. It is for watching only; DMW decides nothing by it. It needs an **admin key** of
each provider, which reads the costs but cannot call an LLM. One file per key, holding only
the key, readable by the server (on Docker, a read-only secret).

**OpenAI**

1. As an owner of the OpenAI organization, open
   [Admin keys](https://platform.openai.com/settings/organization/admin-keys) and create one.
2. Save it in a file on the server and name the file in the server's configuration.
3. Optionally give the project ID (`proj_…`) of the server's keys, so only that project's
   costs and limit are shown.

DMW shows this month's costs and the monthly hard spend limit set under **Limits**.

**Anthropic**

1. As an admin of the Claude Console organization, open **Settings › Admin keys** and create
   one. (Individual accounts have no Admin API.)
2. Save it in a file on the server and name the file in the server's configuration.
3. The Console's spend limit can't be read through the API: type it in as well, to see it
   beside the spend.

DMW shows this month's costs from Anthropic's cost report.

The configuration, with example paths:

```toml
[threads.server_keys.provider_spend]
openai_admin_key_file = "/run/secrets/openai-admin-key"
openai_project_id = ""
anthropic_admin_key_file = "/run/secrets/anthropic-admin-key"
anthropic_spend_limit_usd = "100"
```

Restart the server. The page then reads both providers, at most every five minutes. If a
reading fails, it says why, such as a refused key, and never shows zero.
