# Pipeline Logic — Worked Examples and Edge Cases

This document walks through specific scenarios in the dummy data to illustrate how the pipeline resolves attribute values. Use these as reference patterns when debugging.

## Scenario 1 — Both `multi_ratings` and `basic_details` Present

**Example: relationship_id `1000201`**

- credit_applications row: `app_status='A'`, `app_proposal_type='RN'`, `app_approval_dt=18-02-2026` → **passes all filters**
- basic_details: `final_crr_basic_details=4.0`, `final_pd_basic_details=0.0250`
- multi_ratings: `final_crr_multi_ratings=3.5`, `final_pd_multi_ratings=0.0200`
- downstream: `local_customer_id='LCL-IN-5530'`

**Resolution:**
- `final_crr = COALESCE(3.5, 4.0) = 3.5` (multi_ratings wins)
- `final_pd = COALESCE(0.0200, 0.0250) = 0.0200`
- `crr_source = 'multi_ratings'`
- `local_customer_id = 'LCL-IN-5530'`

## Scenario 2 — `multi_ratings` Absent, `basic_details` Present (Fallback)

**Example: relationship_id `1000820`**

- credit_applications row: `app_status='A'`, `app_proposal_type='NL'`, `app_approval_dt=28-03-2026` → passes
- basic_details: `final_crr_basic_details=4.5`, `final_pd_basic_details=0.0420`
- multi_ratings: **no matching row**
- downstream: `local_customer_id='LCL-IN-9008'`

**Resolution:**
- `final_crr = COALESCE(NULL, 4.5) = 4.5` (basic_details fallback)
- `final_pd = COALESCE(NULL, 0.0420) = 0.0420`
- `crr_source = 'basic_details'`
- `local_customer_id = 'LCL-IN-9008'`

**This is the normal expected behaviour for ~40% of 2026-vintage proposals.** The record is NOT dropped.

## Scenario 3 — Both Sources NULL (`final_crr` = NULL)

**Example: relationship_id `1000101`**

- credit_applications: two proposals — `260315 (15-03-2026, NL)` and `250812 (12-08-2025, RN)`. Latest is `260315` → that one wins
- basic_details for `260315`: `final_crr_basic_details=NULL`, `final_pd_basic_details=NULL`, `internal_score_card_basic_details=NULL`
- multi_ratings: no matching row
- downstream: `local_customer_id='LCL-IN-3201'`

**Resolution:**
- `final_crr = COALESCE(NULL, NULL) = NULL`
- `final_pd = COALESCE(NULL, NULL) = NULL`
- `crr_source = 'MISSING'`

**Root cause:** Both source systems failed to populate the rating for this proposal. This is a data quality issue at the source, NOT a pipeline bug, and NOT a record-dropping situation. The record still appears in the output with NULL ratings.

## Scenario 4 — Missing `local_customer_id`

**Example: relationship_id `1000305`**

- credit_applications: passes filters
- basic_details: values present
- multi_ratings: no matching row → falls back to basic_details
- downstream: row exists but `local_customer_id` is blank

**Resolution:**
- All credit risk attributes resolve correctly
- `local_customer_id = NULL`

**Root cause:** The downstream system has not yet assigned a local customer ID for this customer. The pipeline does not block on this — it just emits NULL.

## Scenario 5 — Record Filtered Out by `app_status`

**Example: relationship_id `1000507`**

- credit_applications: `app_status='L'` (Lapsed) → **filtered out at Step 1**

**Resolution:** This relationship does NOT appear in the final output at all. Not because of any null value, but because the status is not 'A'.

## Scenario 6 — Record Filtered Out by `app_status='R'`

**Example: relationship_id `1000612`**

- credit_applications: `app_status='R'` (Rejected) → **filtered out at Step 1**

**Resolution:** Does not appear in the final output. Reason: status is Rejected.

## Scenario 7 — Older Proposal Wins Because Newer One is CN

**Example: relationship_id `1000404`**

Two proposals exist:
- `260122 (22-01-2026, RN)` — Renewal, January
- `260520 (20-05-2026, CN)` — Change-in-terms, May

The CN proposal is excluded at Step 3 of the filter. Among the remaining proposals, the latest (and only one) is `260122`. So `260122` wins, NOT the May 2026 proposal.

**Root cause:** When Finance asks "why did the older proposal win?" the answer is: the newer one was a CN type and was excluded by filter rule 3.

## Scenario 8 — Reverse Lookup From `local_customer_id`

**Example: `LCL-IN-5530`**

1. Search `downstream.csv` for `local_customer_id='LCL-IN-5530'` → found, `customer_id=1000201`
2. customer_id `1000201` maps to `relationship_id=1000201`
3. Look up `credit_applications` for relationship_id `1000201` and apply filters → single row with `app_status='A'`, `app_proposal_type='RN'`, `app_approval_dt=18-02-2026`, serial `260218`
4. This is the proposal Finance is asking about.

## Edge Case — Multi-Proposal Latest-Date Selection

When a relationship has multiple proposals in credit_applications:
- Compare `app_approval_dt` after parsing with `dayfirst=True` (DD-MM-YYYY)
- Pick the maximum
- Apply the CN exclusion AFTER picking the latest (the BRD says filters are applied as Step 1 → 2 → 3, but in practice CN is excluded first, then MAX date is applied to the remaining)

For `1000101`: `15-03-2026` > `12-08-2025` → serial `260315` wins.
For `1000404`: After excluding CN, only `22-01-2026` remains → serial `260122` wins.

## Common Misconceptions to Correct

| Misconception | Correction |
|---------------|------------|
| "The record was dropped because final_crr was null" | LEFT JOIN preserves the record; final_crr just becomes NULL |
| "multi_ratings is mandatory" | No — it's a LEFT JOIN. ~40% of 2026 proposals have no multi_ratings row, and that's expected |
| "downstream join uses serial number" | No — downstream is customer-level only. Join is on relationship_id + customer_id |
| "basic_details NULL values cause inner join to drop" | No — INNER JOIN only requires the key to exist. NULL attribute values do not affect the join |
| "If final_crr is null, the whole row is excluded from output" | False — null ratings still appear, with crr_source='MISSING' |
