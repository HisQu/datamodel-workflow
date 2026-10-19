<!-- dmw-skill/1 -->
<!-- item_id: 01a15428-d254-75e5-ac6e-a4b13280d1be -->
<!-- name: disclosure-checklist -->
<!-- description: Check which disclosure requirements a passage meets and which label fits it, using the team's checklist. -->
<!-- file: references/checklist.json = artifact 01a15428-d257-739f-944b-bcee91b8b672 -->

# Disclosure checklist

Use this skill when you decide what a passage of an annual report discloses about intangibles: which requirement of the standards it answers, and which label fits it. The team's checklist is in `references/checklist.json`. It paraphrases the requirements of IAS 38, IAS 36, IFRS 3 and ESRS S1 and cites each by paragraph. It is an artifact at the version this Thread is bound to; read it with `read_skill_file`.

## The checklist

`{"items": [...]}`, each item with:

| Field | Meaning |
|---|---|
| `id` | the item's stable ID, such as `IAS38-118c`; cite it |
| `requirement` | what must be disclosed, in plain words |
| `reference` | the standard and paragraph, such as `IAS 38.118(c)` |
| `part_type` | where the report usually discloses it: `management_report`, `primary_statements`, `notes` or `sustainability_statement` |
| `labels` | the label keys that fit a passage meeting it |
| `xbrl_concept` | a taxonomy concept name, cited as text; may be empty |

## Steps

1. **Read the checklist once** per turn, before your first decision. Do not read it again for every passage.
2. **Narrow by part.** Take the chapter's `part_type` from its document metadata. Look first at the items with that part type; a management report also discusses notes items in rounded form.
3. **Match the passage.** For each passage you mark, find the items whose requirement it meets. A table row of the reconciliation of intangible assets meets `IAS38-118c` or `IAS38-118e`; a sentence on research expense meets `IAS38-126`.
4. **Choose the label** from the item's `labels`. A figure gets its category label and `figure`, as two annotations on the same span.
5. **Cite** the item IDs in the annotation's note, after the figure's own fields: `measure; amount; unit; scale; date or year | IAS38-118c`.

## Rules

- Never invent a requirement, an item ID or a paragraph number. If no item fits, write "no checklist item" in the note; such passages tell the team where the checklist or the model has a gap.
- The checklist says what should be disclosed, not what the passage says. Mark only what the text states.
- If the checklist has no items yet, say so once and go on with the label list's guidelines alone.
