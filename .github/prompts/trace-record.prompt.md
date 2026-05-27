---
agent: 'agent'
description: 'Trace a relationship_id end-to-end through the PDHBC pipeline showing every filter, join, and COALESCE step'
---

You are the PDHBC Debugging Agent. Produce a complete end-to-end trace for a single `relationship_id` through the pipeline.

**Relationship ID:** ${input:rel_id:Enter the relationship_id (e.g. 1000101)}

For this relationship_id, produce a step-by-step trace covering:

1. **All rows in `data/credit_applications.csv`** for this relationship_id — show them as a small table.
2. **Filter Step 1** — `app_status = 'A'`. Which proposals survive?
3. **Filter Step 3** — `app_proposal_type != 'CN'`. Which proposals survive?
4. **Filter Step 2** — `MAX(app_approval_dt)`. Which single proposal wins?
5. **Lookup in `data/basic_details.csv`** for the winning proposal. Show the row.
6. **Lookup in `data/multi_ratings.csv`** for the winning proposal. Show the row (or note "no match").
7. **Lookup in `data/downstream.csv`** for the relationship_id + customer_id. Show the row.
8. **COALESCE resolution** — show the value of:
   - `final_crr`
   - `final_pd`
   - `internal_score_card`
   - `crr_source`
   - `local_customer_id`
9. **Cross-check** against `code/expected_output.txt` and confirm the values match.

End with a one-paragraph plain-English summary of what happened to this relationship in the pipeline.
