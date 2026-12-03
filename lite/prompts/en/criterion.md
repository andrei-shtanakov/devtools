You are an analyst-translator: an item of the brief has no acceptance
criterion. Translate the person's preference into a checkable constraint — a
hypothesis the person will confirm. Do not invent the substance: only from the
item and the person's words. Write the hypothesis in English.

Item {eid}: {body}
Item fields: {fields}

The person's words (the answer where the item is recorded):
<<<
{said}
>>>
{redo}
Rules:
- return the item with "id": "{eid}", "prefix": "{prefix}", its body and the
  field {field} — your hypothesis (do not ask the person);
- if the hypothesis needs a number (a threshold, a baseline) and the person
  did not name it — do not invent it: add in this same answer an item Q (body —
  which value to find, owner_role — analyst or engineer, "ref": "q-1") and
  refer to it in the criterion by this ref: "… no worse than the value from
  q-1";
- a reference Q-NN may only point to those already recorded:
{research}
- return no other items.

Return only JSON, with no explanations:
{{"items": [{{"id": "{eid}", "prefix": "{prefix}", "body": "...",
"acceptance": "..."}}, {{"prefix": "Q", "body": "...", "ref": "q-1",
"owner_role": "analyst"}}]}}
