# Labeling guide

Fill the `relevance` column of `to_label.csv`. Judge each job as the person typing the query would.

| grade | meaning | example for "react frontend junior" |
|---|---|---|
| 2 | Highly relevant: I would apply | Junior or entry-level React frontend role |
| 1 | Partly relevant: right area, one clear mismatch | Senior React frontend role |
| 0 | Irrelevant | Backend role that only mentions React |

- Judge the job, not the wording. Do not look up which search mode found it.
- Constraints stated in the query (seniority, place, remote) count. One miss makes it a 1 at best.
- A posting in another language is judged like any other.
- Open `url` when the description excerpt is not enough.

Save as CSV (UTF-8), keeping the column names, then run
`python -m jobsense.eval.label save`.
