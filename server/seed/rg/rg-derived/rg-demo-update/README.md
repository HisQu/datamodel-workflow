# RG demo update: a targeted seed

Moves a server's RG demo step and demo Workflow (`../rg-demo-examples`) from the versions F163
loaded on 3 Nov 2026 to the current ones, and nothing else; it holds no file of its own.

The change: the demo step reads RG's modelling conventions (role `ontology_conventions`) as its
extraction guideline, in place of the annotation guideline. The conventions say how a regest's
date is written (rule 2.9: `fcx:dateRecord` to a `time:GeneralDateTimeDescription` with
`time:hasTRS fcx:julianCalendar`, `time:year`, `time:month`, `time:day`); the annotation
guideline does not. On a sandbox at the live commit, after the core repin
(`../rg-core-repin`), demo Runs on RG III 01213 wrote those parts 2 of 2 times with the
conventions and 0 of 2 times with the annotation guideline (Johannes, 3 Nov 15:29: "it told us
no date time is in").

```
just deploy-load https://<domain> seed-rg-demo-update <email> <RG project ID>
```

It stops before writing anything if either item is at another version than F163's.
