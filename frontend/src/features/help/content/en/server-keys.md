# Server keys

Server keys let people work in the browser, without a DMW Connector on their PC: their agents
run on API keys the server holds. Who may use them is a group permission that only those who
manage server keys give, and each key has a monthly budget.

## Add a key {#add-a-key}

1. Open **Administration › Server keys** and fill in **Add key**: a name, the provider and
   the API key.
2. Give the key a budget in calls and tokens per month, or leave a field empty for no
   limit. DMW counts each turn against it and refuses a turn once the budget is used up.
3. Press **Add key**. DMW checks the key with the provider before it stores it, encrypted.
   It is never shown again, only its last four characters.

Use a key of its own for DMW, and set a spend limit for it at the provider as well. Revoking
it in DMW deletes DMW's copy; revoke it at the provider too.

If the page says server keys are off, a file with a key-encryption key is missing or can't be
used: whoever runs the server sets them in `[vault]` in its configuration, the current one as
`key_encryption_key_file`.

## Who may use them {#who-may-use-them}

Using the keys is the permission **Run agents on the server's API keys**, switched on for a
group. Only those who manage server keys and budgets can switch it on, with a reason; from
then on, the group's managers decide who is in it:

1. On an installation group under **Administration › Groups**, such as "Historians", it
   applies in every project that includes the group. On one of a project's own groups, under
   the project's **Settings › Access**, it applies in that project.
2. Switching it off ends it at once.

Each of these people gets a **DMW server** among their DMW Connectors and can connect Runs to
it. Everyone else uses the DMW Connector on their own PC. In a shared Run, each person's
messages run as their own: on a DMW server, anyone without the permission is refused and uses
their own DMW Connector instead.

A person keeps access to the DMW server as long as at least one of their groups gives them
the permission somewhere.

## See the spend at the providers {#provider-spend}

**Spend at the providers** shows what the providers count this month, beside DMW's own count
per key. It is for watching only; DMW decides nothing by it. It needs an **admin key** for
each provider, which reads the costs but cannot call an LLM. One file per key, holding only
the key and readable by the server (on Docker, a read-only secret).

**OpenAI**

1. As an owner of the OpenAI organization, open
   [Admin keys](https://platform.openai.com/settings/organization/admin-keys) and create
   one.
2. Save it in a file on the server and name the file in the server's configuration.
3. Optionally give the project ID (`proj_…`) of the server keys, so only that project's costs
   and limit appear.

DMW shows this month's costs and the fixed monthly spend limit set under **Limits**.

**Anthropic**

1. As an admin of the Claude Console organization, open **Settings › Admin keys** and create
   one. (Individual accounts have no Admin API.)
2. Save it in a file on the server and name the file in the server's configuration.
3. The Console's spend limit can't be read through the API: enter it as well, to see it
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

Restart the server. The page then reads both providers, at most every five minutes. If
reading fails, it says why, such as a refused key, and never shows zero.
