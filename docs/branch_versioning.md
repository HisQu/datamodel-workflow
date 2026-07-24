# Branch and Versioning Developer Guide

This document explains how ontology branches, MongoDB collections, GitHub
branches, and version tags fit together.

## Purpose

The app supports parallel ontology workstreams. A branch is not only a GitHub
branch: it is also a scoped set of MongoDB collections and a frontend selection
state. The goal is that reviewers can switch branches and see the matching
annotations, generated ontologies, ontology versions, and GitHub files for that
branch.

The main source files are:

- `src/datamodel_workflow/branch_storage.py`
- `src/datamodel_workflow/github_io.py`
- `src/datamodel_workflow/routes/ontology.py`
- `frontend/src/ontologyBranch/OntologyBranchContext.tsx`
- `frontend/src/ontologyBranch/BranchSelector.tsx`

## Branch Registry

Branch metadata is stored in the MongoDB collection configured by
`ONTOLOGY_BRANCHES_COLLECTION`, defaulting to `ontology_branches`.

Each branch record contains:

- `branch_slug`: stable URL/API identifier, such as `main` or `dev_test`
- `branch_name`: human-readable name
- `github_branch`: GitHub branch name, currently the same as `branch_slug`
- `github_tag_scope`: prefix of immutable version tags; branch records created
  before this field existed fall back to `branch_slug`
- `annotation_collection`: scoped annotation collection name
- `ontology_collection`: scoped ontology collection name
- `latest_version`: latest ontology version known for the branch
- `status`: active/deleted lifecycle marker

`main` is bootstrapped automatically by `ensure_main_branch()` during app
startup. Non-main branches are created through
`POST /api/github_ontology/branches`.

## Collection Scoping

Branch-specific data isolation happens through scoped collection names. The
backend resolves every branch-aware request into a `BranchContext`:

```python
BranchContext(
    branch_slug="dev_test",
    github_branch="dev_test",
    annotation_collection="annotations_dev_test",
    ontology_collection="ontologies_dev_test",
)
```

The exact collection-name rules are delegated to `MongoDBAPI.collection_scopes`.
Application code should not hand-build scoped collection names. Use
`branch_storage.resolve_branch_context(...)` and then pass the returned context
to the relevant storage helper.

## Frontend Branch State

The active branch is managed by `OntologyBranchContext`.

The frontend stores the active branch in three places:

- React context state
- `localStorage` under `ontologyBranch`
- URL query parameter `branch`

The URL is the strongest visible signal. `main` is treated as the default branch
and is omitted from the URL. Non-main branches are written as `?branch=<slug>`.

Components should read branch state through:

```ts
const { activeBranch, activeBranchInfo } = useOntologyBranch();
```

API calls that depend on branch state should include the branch explicitly in
the request body or query string.

## GitHub Branches and Tags

### Canonical ontology identity

DMW treats a branch and version as one domain value:

```json
{
  "branch": "dev_test",
  "version": "1.16.2"
}
```

Use `OntologyVersionIdentity` in backend code and `ontologyVersionIdentity(...)`
in frontend request construction. The scoped tag `dev_test_v1.16.2` is derived
from this value; it is not a separate user-controlled identifier. Legacy API
clients may still send `branch` and `ontology_version`/`version`, but the request
adapter immediately creates the canonical identity and rejects any disagreement.

GitHub writes have no default branch. Every write must receive the target branch
explicitly, and release tags must come from `OntologyVersionIdentity.tag_name`.
This prevents a missing field or a foreign scoped version from falling through
to `main`.

The ontology repository is accessed through `src/datamodel_workflow/github_io.py`.
Relevant constants are:

- `ONTOLOGY_TTL_RAW`: `files/raw/rg_ontology.ttl`
- `ONTOLOGY_TTL_PROCESSED`: `files/processed/rg_ontology.ttl`
- `ANNOTATION_GUIDELINES_PATH`: generated annotation guidelines
- `VERSION_FILE`: `VERSION`
- `CHANGELOG_FILE`: `CHANGELOG.md`

Version tags are scoped by branch. A semantic version `1.16.2` on branch `main`
becomes:

```text
main_v1.16.2
```

The same version on branch `dev_test` becomes:

```text
dev_test_v1.16.2
```

The backend helper `build_scoped_tag_name(branch_slug, version)` is the source of
truth for tag names. The frontend usually displays unscoped versions such as
`v1.16.2`, while the backend converts them to scoped tags before fetching files.

## Creating a New Ontology Branch

Creating a branch through `POST /api/github_ontology/branches` performs both
GitHub and MongoDB work:

1. Validate the branch slug.
2. Ensure the branch does not already exist.
3. Process the provided raw TTL into processed TTL.
4. Create a GitHub branch from `main`.
5. Write raw TTL, processed TTL, generated guidelines, `VERSION`, and
   `CHANGELOG.md` to the new GitHub branch.
6. Create the first scoped tag for the branch.
7. Create the MongoDB branch registry record.
8. Invalidate cached GitHub file/tag reads.

The frontend branch creation dialog uses `VersionBumpDialog` to collect the
initial version bump type and changelog text.

## Uploading a New Ontology Version

The existing upload endpoint is `POST /api/github_ontology/upload`.

It is used when a user imports/uploads a TTL file and, in merge workflows, when
a merged ontology should become the next official ontology version.

The route:

1. Resolves the active branch.
2. Processes raw TTL.
3. Regenerates annotation guidelines.
4. Writes raw TTL and processed TTL to the active GitHub branch.
5. Updates `VERSION`.
6. Prepends a changelog entry.
7. Creates the scoped tag.
8. Updates `latest_version` in the branch registry.
9. Invalidates GitHub response cache entries.

## Fetching Versions

The frontend loads available ontology versions with:

```text
GET /api/github_ontology/tags?branch=<branch_slug>
```

The backend fetches all GitHub tags and filters them by branch prefix. It returns
display names like `v1.16.2`, not the full scoped tag name. When a specific file
is requested, the backend rebuilds the scoped tag with
`build_scoped_tag_name(...)`.

This means frontend code should usually pass the active branch plus the display
version. It should not manually construct scoped tag names.

## Cache Notes

GitHub reads use a `requests_cache.CachedSession` configured in `github_io.py`.
Writes call `_invalidate_cache_urls(...)` for the files and tag lists that may
have changed.

If GitHub state looks stale during development, check:

- whether the write route invalidated the relevant file paths
- whether the active branch in the URL/context matches the branch being viewed
- whether a scoped tag was created for the expected branch/version pair

## Developer Rules of Thumb

- Resolve branch state at the route boundary with
  `branch_storage.resolve_branch_context(...)`.
- Do not manually concatenate collection names.
- Do not expose scoped tag names to the UI unless debugging.
- Use `build_scoped_tag_name(...)` for GitHub tag fetches and tag creation.
- Update `latest_version` only after the GitHub write/tag step succeeds.
- Keep generated ontology records in the branch-scoped ontology collection.
