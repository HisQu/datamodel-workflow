# RG render retirement: a targeted seed

Removes RG's "Render the regests" Workflow, its step and the tool `render_regests`
(document-view.md §6 package 4, I1) from a server's RG project, and nothing else: it replaces no
item and holds no file of its own. Documents reads every document in DMW's own reader, so
nothing starts the Workflow any more.

What stays: every recorded Run of the Workflow, its outputs and its pages, opened from the Run
(`GET /threads/{thread}/entries/{entry}/html-page`); the items' earlier versions in the
project's history, which those Runs pin; and the project's hosted source "Ontology-Development",
whose commits those Runs read. A full RG load (`seed-rg`, `seed-rg-full`) retires the same
three items (`../seed.json` `retired`).

The tool is an executable item: its removal counts only with a curator other than the one who
proposed it (reviews.md R-2), so the load may stop with "some items lack a curator" until a
second RG curator approves it in Reviews; the next run merges it. It is its own load so the
view item's step (`../view-profile`) never waits for that approval.

```
just deploy-load https://<domain> seed-rg-render-retirement <email> <RG project ID> --password-stdin
```

Run again after it merged, it finds none of the three and changes nothing.
