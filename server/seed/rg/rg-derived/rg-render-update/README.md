# RG render update: a targeted seed

Moves a server's "Render the regests" tool, step and Workflow (`../../items/`) from the
versions RG shipped at origin/v2 `73c110e82` to the regest review's (origin/v2 `c2110078b`:
the regest's date and archive reference, "Nicht gezeigt" for statements the view does not
show, institutions under "Institutionen"), and nothing else; it holds no file of its own. A
plain load keeps an existing item, so without it a server keeps the old rendering.

The tool is an executable item: a change to it counts only with a curator other than the one
who proposed it (reviews.md R-2). So the load opens its change set and stops with "some items
lack a curator" until a second RG curator approves it in Reviews; the next run merges it. It
is its own load so that the ontology repin (`../rg-core-repin`) never waits for that approval
(Johannes, 3 Nov 17:47: split).

```
just deploy-load https://<domain> seed-rg-render-update <email> <RG project ID>
```

It stops before writing anything if any of the three items is at another version.
