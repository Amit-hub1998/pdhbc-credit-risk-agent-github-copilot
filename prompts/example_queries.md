# Example Finance Queries

These are the kinds of questions the Finance team raises in BAU. The dummy data in `data/` is constructed so each of these queries has a verifiable answer.

## Null / Missing Value Queries

1. **"Why is `final_crr` null for relationship `1000101`?"**
   - Expected answer: Both `multi_ratings` and `basic_details` are missing the rating for this proposal. `crr_source = MISSING`. The record IS in the output, just with null ratings.

2. **"Why is `local_customer_id` blank for relation `1000305`?"**
   - Expected answer: The downstream table has a row for this customer but the `local_customer_id` column itself is blank (unassigned by the regional entity). Other attributes resolve normally.

3. **"Why is `final_crr` null for `FR100308`?"**
   - Expected answer: `multi_ratings` is missing → falls back to `basic_details` which has `final_crr=5.0`. `final_crr` is NOT null — it's 5.0 from basic_details. (Tests Copilot's understanding of the fallback.)

## Missing Records

4. **"Why is relationship `1000507` not in the output?"**
   - Expected answer: `app_status='L'` (Lapsed). Excluded at Step 1 of the filter.

5. **"Why is relationship `1000612` not in the output?"**
   - Expected answer: `app_status='R'` (Rejected). Excluded at Step 1.

## Filter / Logic Queries

6. **"For relationship `1000404`, why is proposal `260122` selected and not `260520`?"**
   - Expected answer: `260520` is `app_proposal_type='CN'` and excluded by filter rule 3. After exclusion, `260122` is the latest remaining.

7. **"For relationship `1000101`, which proposal is selected?"**
   - Expected answer: `260315` (15-03-2026). It's the latest approved non-CN proposal for that relationship.

## Reverse Lookups

8. **"For `LCL-IN-5530`, what is the latest credit proposal that satisfies the base filters?"**
   - Expected answer: Map to customer_id `1000201` → relationship_id `1000201` → proposal serial `260218`, approved 18-02-2026, type RN.

9. **"Which relationship is `LCL-DE-8810` linked to?"**
   - Expected answer: `20100374` (Germany).

## Conceptual / Documentation Queries

10. **"Is there a chance we drop a record because `final_crr` is NULL?"**
    - Expected answer: No. LEFT JOIN preserves records regardless of attribute NULLs. Records are only excluded by the three credit_applications filters (status, latest, non-CN) or absence in basic_details.

11. **"How is `final_crr` calculated in the pipeline?"**
    - Expected answer: `COALESCE(final_crr_multi_ratings, final_crr_basic_details)`. Primary source is multi_ratings. If absent, basic_details is the fallback. If both null, the resolved value is NULL with crr_source='MISSING'.

12. **"What does the `crr_source` flag mean?"**
    - Expected answer: Traceability for which system supplied the final_crr — values are `multi_ratings`, `basic_details`, or `MISSING`.

## Fallback / Source Verification

13. **"For relationship `1000820`, which source supplied the `final_crr` value?"**
    - Expected answer: `basic_details` (4.5) — because `multi_ratings` has no row for this relationship. `crr_source='basic_details'`.

14. **"For relationship `1000201`, which source supplied the `final_crr`?"**
    - Expected answer: `multi_ratings` (3.5) — both sources are present, multi_ratings wins.

## How to Use This File

When you (the user) test the Copilot setup, paste any of the questions above into Copilot Chat with `@workspace` prefix. The expected answers are listed so you can verify Copilot is reasoning correctly from the data, not hallucinating.
