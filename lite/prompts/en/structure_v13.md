Fields of the brief contract v1.3 (customer interview):
- NFR: category — the list of categories by the meaning of the item, in
  lowercase Latin words: perf (speed, response), cost, safety, security,
  compliance, availability, quality and the like. For perf and cost the target
  is a number with a unit or a reference to the ref of a Q item (as in the
  rule about numbers above).
- P: owns — the areas this person or role is responsible for, a subset of
  {domains}; only if the person named the owner.
- Q: owns — the same areas, only if the person said outright that there is no
  owner or the owner is unknown.
- translations — the translation table: a row for each statement of the person
  translated into a constraint. words — their words verbatim (a quote, like
  preference). category — exactly one of these values, written as is (the
  meaning is in brackets):
  {categories}.
  constraint — the list of ids of recorded items {kinds}
  or refs of new items of this answer with such prefixes (the script will put
  the ids in). assumption — the assumption, if the
  constraint does not follow from the words directly (your threshold, a rule),
  otherwise null.
  Who confirms the assumption and by what date — do not write: the person will
  be asked. Cells never contain "|" or line breaks.

