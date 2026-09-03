# Regest Search Flow

## 1. Search UI and User Input

The Regest search interface is rendered inside the **Drawer** component.

The main search logic is handled by `handleSearch()`.

The user's input is stored in the React state variable:

```js
const [searchQuery, setSearchQuery] = useState("");
```

* `searchQuery` contains the current user input.
* `setSearchQuery()` updates the value.
* `handleSearch()` uses `searchQuery` when the user performs a search.

The **search filter** determines which `regest_type` is requested.

---

## 2. Regest ID Normalization

Before making the API request, the entered Regest ID is processed by:

```text
normalizeRegestIdInput()
```

The function performs the following steps:

1. Trims whitespace from the input.
2. Checks whether the input is already in the long Regest ID format.
3. If it is already in long format, the ID is returned directly.
4. Otherwise, the short format is converted into the corresponding long format.
5. The input values are validated against the allowed ranges.

Checks occur via Regex.

### Currently accepted formats

Examples of accepted Regest IDs are:

```text
1/23
5/63
10100003
```

The short formats are converted into the corresponding long Regest ID before the API request is made.

There is currently no explicit handling for invalid syntax in short-form Regest IDs, but adding such validation would be useful.

---

## 3. Initial Regest API Request

After normalization, `handleSearch()` requests the concrete Regest.

The request has the following structure:

```text
/api/regest/{regestId}?branch={activeBranch}
```

The important parameters are:

* `regestId` — the normalized Regest ID.
* `branch` — the currently active branch.

The requested `regest_type` is determined by the search filter.

---

## 4. Backend Flow

The request is handled by the backend.

The relevant flow is approximately:

```text
/api/regest/{id}
        |
        v
regest.py
        |
        v
get_single_regest()
        |
        v
rg_raw.get_regest_raw_by_regest_id()
        |
        v
get_collection()
        |
        v
MongoDB collection.find_one()
```

### `get_single_regest()`

The function `get_single_regest()` is responsible for retrieving the requested Regest and handling the requested data type/version.

The backend distinguishes between different `regest_type` values, such as:

```text
raw
annotated
ontology
```
If regest_type is not specified, the system first checks whether an annotation exists. If no version is provided, the latest annotation version is selected. Afterwards, the system checks whether an ontology is linked to that annotation.

This means that a newer annotation without a linked ontology can be selected even though an older annotation with a linked ontology exists. This behavior should be reconsidered. I believe it would be preferable to select the latest annotation that has a linked ontology when no version is explicitly provided.

---

## 5. MongoDB Data Access

The backend uses MongoDB to retrieve the Regest data.

The relevant backend code obtains the collection through:

```text
get_collection()
```

and then retrieves the requested document using:

```text
collection.find_one(...)
```

The raw Regest data is accessed through:

```text
RG_raw
```

and:

```text
rg_raw.get_regest_raw_by_regest_id()
```

The backend can therefore locate the concrete Regest document based on the normalized Regest ID and the requested data type.

---

## 6. Metadata and Versions

After retrieving the concrete Regest, the frontend also requests metadata.

The request has a structure similar to:

```text
/api/regests/metadata?regest_type=raw&sort_by=version&page=1&page_size=200&regest_id=10400003&branch=main
```

The metadata request returns all available versions of the selected Regest. The regest_type is determined based on the API response: if an annotation or ontology is found, the system searches for the available versions of the corresponding type.

---

## 7. Regest Neighbors

The application also requests neighboring Regests.

The request has the following structure:

```text
/api/regests/neighbors/{regestId}?branch={activeBranch}
```

The application then retrieves the concrete neighboring Regests.

This enables the neighboring Regests to be loaded in advance, reducing the time needed to access them later.

---

## 8. Active Branch

The active branch is passed to the backend as a query parameter:

```text
?branch=main
```

The branch is therefore part of the data retrieval process.

The frontend also requests:

```text
/api/github_ontology/branches
```
This request checks whether any new branches have been added since the last check.

---


## 9. Main Components and Their Responsibilities

| Component / Function                   | Responsibility                                    |
| -------------------------------------- | ------------------------------------------------- |
| `Drawer`                               | Renders the Regest search UI                      |
| `searchQuery`                          | Stores the user's search input                    |
| `handleSearch()`                       | Orchestrates the search process                   |
| `normalizeRegestIdInput()`             | Validates and converts Regest IDs                 |
| Search filter                          | Determines the requested `regest_type`            |
| `/api/regest/{id}`                     | Retrieves the concrete Regest                     |
| `get_single_regest()`                  | Backend logic for retrieving the requested Regest |
| `rg_raw.get_regest_raw_by_regest_id()` | Retrieves Regest data by ID                       |
| `get_collection()`                     | Provides access to the MongoDB collection         |
| `collection.find_one()`                | Retrieves the matching MongoDB document           |
| `/api/regests/metadata`                | Retrieves metadata/version information            |
| `/api/regests/neighbors/{id}`          | Retrieves neighboring Regest IDs                  |
| `/api/github_ontology/branches`        | Provides branch-related information               |
| `branch` query parameter               | Specifies the active branch for data retrieval    |

---

## 10. Key Points

The most important parts of the Regest search flow are:

1. **The Drawer provides the search UI.**
2. **`searchQuery` stores the user's input.**
3. **`handleSearch()` controls the search process.**
4. **`normalizeRegestIdInput()` converts the user's input into a valid long Regest ID.**
5. **The search filter determines the requested `regest_type`.**
6. **The frontend calls `/api/regest/{id}` to retrieve the concrete Regest.**
7. **`get_single_regest()` handles the backend retrieval logic.**
8. **MongoDB provides the underlying Regest document.**
9. **Metadata requests are used to determine available versions.**
10. **Neighbor requests retrieve surrounding Regests.**
11. **The active branch is passed to the API so the request is associated with the selected branch.**
12. **`handleSearch()` brings the retrieved data together and updates the Drawer UI.**
