The person corrects items already collected in a requirements interview.

Current items:
{existing}

The person's correction:
<<<
{text}
>>>

Return only the changed items: each with its "id" (from the list above), the
same "prefix", the new "body" and fields; do not include items the correction
does not touch. Change only what the correction says, invent nothing. Fields as
in the list: traces — ids of existing items, priority — one of Must, Should,
Could, Won't, acceptance, target. Allowed prefixes: {prefixes}.
If it is unclear which item or what to change — items is empty, and "ask" holds
one short question in plain words, in English, without ids.

Return only JSON, with no explanations:
{{"items": [{{"id": "FR-01", "prefix": "FR", "body": "...", "traces": ["G-01"],
"priority": "Must", "acceptance": "...", "target": null}}], "ask": null}}
