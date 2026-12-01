# RG extraction in a checked draft: a targeted seed

Johannes, 1 Dec 07:29: "I would rather have the agent work on the file that it has, having also
the tooling for checkign output in the step where the agent works, so it can save its output
directly in file and correct the file and submit the file to the human review when it was checked
and is ready by its own standards" ([threads.md T-3b](../../../../../docs/components/threads.md));
08:14: the condensed skill names no real RG entry. An agent step writes its instance data into a
draft file, checks it with `check_instance_data` and submits it with `submit_instance_data`, which
takes no statements any more. This seed moves RG's two extraction Workflows to that way of
working, as one change set, and nothing else; it holds no file of its own. The items are in
`../rg-demo-examples/items/`.

- **"rg-extraction-profile"** (replaced, `skills/`): its example is an invented entry, written as
  one line of the draft; "Before you submit" checks the draft, corrects the lines named, then
  submits.
- **"Extract an RG entry in a checked draft"** (added, `prompts/`): the agent instructions of the
  extract step below. Read the skills, open the profile only for a construction the skill names,
  write the draft a few statements at a time, check, correct, submit; a draft an earlier turn left
  is checked first and continued. It names no entry.
- **"Extract instance data with the extraction profile"** and its Workflow (replaced, `steps/`,
  `workflows/`): the step pins those instructions and the library's extract prompt at its new
  version, which asks for the draft; the Workflow runs that step.
- **The demo Extraction and its extract step** (replaced, `workflows/`, `steps/`): the step pins
  the library's extract prompt at its new version; nothing else changes. The copy above derives
  from this version (P-16), so it comes along.

The library's extract prompt itself reaches every server with the release: the server loads the
library at its start and pins the new version in each project. So this load runs after that
deploy, never before it.

```
just deploy-load https://<domain> seed-rg-extraction-draft <email> <RG project ID> --password-stdin < <card file>
```

It reports 1 added and 5 replaced. It reads the project's versions first and writes nothing if one
of the five is at another version than the one `../rg-extraction-skill` left on live on 1 Dec
(06:42, change set `01a2301b-2594-72a2-96be-d00aa040d339`), or the new prompt is there at another
version. A run again finds all six at this seed's versions and changes nothing. An edit made on
the server since is refused, never overwritten.

"rg-worked-vitae", the profile's reference and "Model a new regest entry (demo)" do not move.
