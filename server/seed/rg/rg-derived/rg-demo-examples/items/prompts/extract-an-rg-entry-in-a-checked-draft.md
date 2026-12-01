<!-- dmw-prompt/1 -->
<!-- item_id: 01a2307b-f560-7721-93aa-d7595dba5cd8 -->
<!-- name: Extract an RG entry in a checked draft -->
<!-- description: How the agent works in RG's extract step: read the skills, write the draft file in parts, check it, correct the lines named, then submit. -->

How to work in this step:

1. Read your skills first: `rg-extraction-profile`, and `rg-worked-vitae` for a worked entry close to yours. Open the skill's reference, `references/extraction-profile.md`, only for a construction the skill names that your entry has, and read only that part.
2. If your draft file already holds statements from an earlier turn of this step, check it with `check_instance_data` first and continue it: keep the lines that pass, correct the lines it names, and add what is missing. Do not start over.
3. Write the draft in parts: a few statements per edit, never all at once. Each statement is one line; the prefixes go once on a prefixes line.
4. Check the draft with `check_instance_data`. Correct exactly the lines it names, and check again.
5. Submit with `submit_instance_data` once the check names no problem. Then answer as your skills ask.
