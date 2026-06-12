# Local Ontology 2.0 Branch Setup

This branch lets `datamodel-workflow` test an ontology from a local
`Ontology-Development` checkout instead of loading ontology files from GitHub tags.

## Required Checkouts

Keep both repositories next to each other under `MEPHISTO`:

```text
MEPHISTO/
  datamodel-workflow/
  Ontology-Development/
```

Use these local branches:

```bash
cd ~/Documents/MEPHISTO/datamodel-workflow
git switch local/ontology-2-barebones

cd ~/Documents/MEPHISTO/Ontology-Development
git switch local/core
```

The ontology checkout must contain:

```text
reasoned.ttl
files/guidelines/rg_annotation_guidelines.md
files/raw/annotation_label_classes.md
```

## Generate Local Guidelines

In `Ontology-Development`, regenerate guidelines from the local `reasoned.ttl` and
the selected label list:

```bash
just guidelines
```

This updates:

```text
files/processed/rg_ontology_annotation_labels.ttl
files/guidelines/rg_annotation_guidelines.md
```

The current local v2 label list is intentionally compact and avoids structural
ontology classes:

```text
Person
Group
Institution
ActorRole
Place
Diocesis
Event
State
CurialUnitOfTransmission
```

## Datamodel `.env`

In `datamodel-workflow/.env`, keep the normal database but write generated test
data into test collections:

```env
MONGO_DB="UserData"
MONGO_URI=mongodb://<user>:<password>@94.16.31.179:27017/UserData

RG_RAW_COLLECTION="RG_raw"
ANNOTATION_COLLECTION="annotations_test"
ONTOLOGIES_COLLECTION="ontologies_test"
```

Add the local ontology override:

```env
LOCAL_ONTOLOGY_PATH="C:/Users/Johannes/Documents/MEPHISTO/Ontology-Development/reasoned.ttl"
LOCAL_ANNOTATION_GUIDELINES_PATH="C:/Users/Johannes/Documents/MEPHISTO/Ontology-Development/files/guidelines/rg_annotation_guidelines.md"
LOCAL_ONTOLOGY_VERSION="2.0"
```

Adjust the paths for another machine.

## Start Locally

From `datamodel-workflow`:

```bash
./.venv/Scripts/python.exe -m uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 1
```

In a second shell:

```bash
cd frontend
BROWSER=none PORT=3000 npm run start
```

Open:

```text
http://localhost:3000
```

## Expected Behavior

The backend exposes exactly one ontology tag for this local setup:

```text
v2.0
```

For tag `v2.0`:

- processed ontology content comes from local `reasoned.ttl`
- annotation guidelines come from local `files/guidelines/rg_annotation_guidelines.md`
- generated annotations are written to `UserData.annotations_test`
- generated ontologies are written to `UserData.ontologies_test`

## Quick Checks

Backend:

```bash
curl http://localhost:8000/docs
```

Frontend:

```bash
curl http://localhost:3000
```

Python override check from `datamodel-workflow`:

```bash
./.venv/Scripts/python.exe -c "from src.datamodel_workflow import github_io; print(github_io._get_github_tags('Ontology-Development')); print(len(github_io.get_processed_ontology_content('2.0')))"
```

Expected first line:

```text
[{'name': 'v2.0', 'commit': 'local'}]
```

## Development Dependencies

For development, `pyproject.toml` can temporarily point dependencies at another
Git branch, a commit, or a local checkout.

Use a Git branch or commit when the dependency should be reproducible on another
machine:

```toml
"rg_ontology_processor @ git+https://github.com/HisQu/Ontology-Development.git@local-generated-guidelines-v2",
"opa @ git+https://github.com/HisQu/OPA.git@my-feature-branch",
"MongoDBAPI @ git+https://github.com/HisQu/MongoDBAPI.git@<commit-sha>",
```

Use a local path only for machine-local development:

```toml
"rg_ontology_processor @ file:///C:/Users/Johannes/Documents/MEPHISTO/Ontology-Development",
"opa @ file:///C:/Users/Johannes/Documents/MEPHISTO/OPA",
```

After changing dependency references, resync the virtual environment from
`datamodel-workflow`:

```bash
uv sync --python 3.12 --dev
```

Local path dependencies are convenient while iterating, but they are not portable.
Before pushing a shared branch, switch them back to a Git branch or commit SHA that
other machines can resolve.

## Notes Before Pushing

- Do not commit real secrets from `.env`.
- Do not commit local dump archives such as `UserData.archive.gz`.
- Make sure `Ontology-Development/files/raw/annotation_label_classes.md` is reviewed
  together with generated guidelines, because it defines which labels can be used
  for local NER.
