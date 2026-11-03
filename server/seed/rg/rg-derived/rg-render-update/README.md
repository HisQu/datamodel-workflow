# RG render update: a targeted seed

Moves a server's "Render the regests" tool, step and Workflow (`../../items/`) from the
versions RG's seed first shipped them in (F63, `e3c404cbd` of 29 Oct; the files at `7980442e4^`),
which the live server still holds, to the regest review's (origin/v2 `c2110078b`:
the regest's date and archive reference, "Nicht gezeigt" for statements the view does not
show, institutions under "Institutionen"), and nothing else; it holds no file of its own. A
plain load keeps an existing item, so without it a server keeps the old rendering: live never
took `7980442e4`'s translated versions (30 Oct), the only change to the three between F63 and
`73c110e82`, and a first `replaces` at `73c110e82`'s versions was refused there on 3 Nov,
writing nothing.

The tool is an executable item: a change to it counts only with a curator other than the one
who proposed it (reviews.md R-2). So the load opens its change set and stops with "some items
lack a curator" until a second RG curator approves it in Reviews; the next run merges it. It
is its own load so that the ontology repin (`../rg-core-repin`) never waits for that approval
(Johannes, 3 Nov 17:47: split).

```
just deploy-load https://<domain> seed-rg-render-update <email> <RG project ID>
```

It stops before writing anything if any of the three items is at another version.
