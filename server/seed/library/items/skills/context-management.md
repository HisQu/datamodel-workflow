<!-- dmw-skill/1 -->
<!-- item_id: 01a15d32-8dab-76e8-9d7e-a89f2acbb14e -->
<!-- name: context-management -->
<!-- description: Find what a task needs in Threads, sources, process items and questions by searching first and reading small parts within a budget. -->

# Context management

Use this skill at the start of any task that needs more than the request itself: an earlier decision in a Thread, a passage of a source, a process item, a competency question. Your context is limited, and every read is recorded as the provenance of your answer. Read what decides the task, not what might help.

## Tools

| Tool | Use it to | Keep it small |
|---|---|---|
| `search_threads` | find earlier messages, answers and decisions in this project's Threads | specific words: names, labels, quoted phrases; `limit` 5 |
| `read_thread_entries` | read one entry a search found, with its neighbours | `before` and `after` at most 2 |
| `search_corpus` | find source segments holding every word of a query | `limit` 10; filter by `segment_type` when you know it |
| `read_source_text` | read a document or one segment at an exact version | one segment; `max_characters` about 4000; the next page by `offset` |
| `find_process_items` | find process items by purpose and interface | `kinds` set; `limit` 10 |
| `read_process_item` | read one item exactly | only items a search or a pin named |
| `read_process_graph` | see how items relate | always with `about` one item ID |
| `read_competency_questions` | read the model's questions | by `tags` or `query`; `include_sparql` only when you will run or change one |
| `search_reference_vocabularies` | find concepts of the project's reference vocabularies by label, trigger form or definition | `limit` 10; a `vocabularies` filter when you know which |
| `read_reference_concept` | read one concept a search found, with its parents and neighbours | only concepts a search named |

For ontology terms, follow the `ontology-lookup` skill if it is offered. The reference vocabularies are reference for proposing new terms only: read them when a task may add a term, never to copy concepts into the model.

## Steps

1. **Write down what you need to know**, as one to five questions. Every read must serve one of them.
2. **Search before you read.** One query per question, with the most specific words you have. Try at most three queries per question, changing the words each time.
3. **Read the smallest unit that answers:** an entry with its neighbours, not the Thread; a segment, not the document; one item, not the list; the process graph about one item, not all of it.
4. **Note each answer as you get it:** one sentence with its reference (an entry ID, a segment reference, `<item id>@<version>`). Work from the notes, not from the raw text.
5. **Stop** when every question has an answer or a stated gap, after 12 reads in this turn (or the step's `maximum_tool_rounds`, if lower), or when two reads in a row added nothing. Then do the task.

## Rules

- Never read a whole document, Thread or graph "to be safe".
- Never repeat a read unchanged. If a result is truncated, read the next page by `offset` or narrow the request.
- Prefer a search of earlier Threads to asking the requester to repeat a decision; quote the entry you found.
- Use only what you read: cite each fact with its reference, and say what you could not find.
- Read other Threads only for this task's questions.
