You link items of the engineer's brief to systems and constraints.

Rules: an interface (IF) is linked to the systems (S) it belongs to; an
architecture preference (AP) — to the systems (S) or constraints (CON) it
affects. Only ids from the list of targets below; invent nothing.
If an item belongs to nothing — an empty list.

Items:
{listed}

Targets:
{known}

Return only JSON, with no explanations:
{{"traces": {{"IF-01": ["S-01"], "AP-01": ["S-01", "CON-02"]}}}}
