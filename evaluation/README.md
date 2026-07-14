# Evaluation guide

`corpus.json` contains 100 deliberately incorrect sentences across ten categories and 25 correct controls. Use it to record LanguageTool rule IDs, detected offsets, false negatives and false positives for every pinned runtime release.

For each rewrite mode, sample at least 20 inputs and score from 1–5 on:

1. meaning/fact preservation;
2. grammatical correctness;
3. fit with the requested tone;
4. naturalness;
5. preservation of names, numbers, dates and URLs.

A release candidate should have no changed names/numbers/URLs, no crashes or invalid JSON, and a mean human score of at least 4 in each dimension. Record results with model revision, backend and prompt version so comparisons remain reproducible.

