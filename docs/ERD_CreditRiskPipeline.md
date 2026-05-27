# Entity Relationship Document — Credit Risk Data Pipeline

Version 1.0 | March 2026

## 1. Relationship Overview

The pipeline joins four entities. `credit_applications` is the anchor table. `basic_details` is an inner-join dependency (proposals must have risk data). `multi_ratings` and `downstream` are left-joined — their absence does not exclude a record.

```
credit_applications  (PK: relationship_id, credit_proposal_serial_no)
   │
   ├── INNER JOIN ──> basic_details   (on relationship_id + credit_proposal_serial_no)
   │                  brings in: customer_id, final_crr_basic_details, final_pd_basic_details,
   │                             internal_score_card_basic_details
   │
   ├── LEFT JOIN ───> multi_ratings   (on relationship_id + customer_id + credit_proposal_serial_no)
   │                  brings in: final_crr_multi_ratings, final_pd_multi_ratings,
   │                             internal_score_card_multi_ratings
   │
   └── LEFT JOIN ───> downstream      (on relationship_id + customer_id  [no serial])
                      brings in: local_customer_id
```

COALESCE resolution:

```
final_crr           = COALESCE(final_crr_multi_ratings,           final_crr_basic_details)
final_pd            = COALESCE(final_pd_multi_ratings,            final_pd_basic_details)
internal_score_card = COALESCE(internal_score_card_multi_ratings, internal_score_card_basic_details)
```

## 2. Entity Definitions

Legend: PK = Primary Key | FK = Foreign Key | PK/FK = both

### 2.1 credit_applications

| Column | Data Type | Constraint | Notes |
|--------|-----------|------------|-------|
| relationship_id | VARCHAR(20) | PK | Root entity key; geography-prefixed |
| credit_proposal_serial_no | VARCHAR(10) | PK | Composite PK; format YYMMDD |
| app_status | CHAR(1) | | A / L / R |
| app_proposal_type | VARCHAR(5) | | RN / CN / NL |
| app_approval_dt | DATE | | DD-MM-YYYY; nullable |

### 2.2 basic_details

| Column | Data Type | Constraint | Notes |
|--------|-----------|------------|-------|
| relationship_id | VARCHAR(20) | PK/FK | FK → credit_applications(relationship_id) |
| customer_id | VARCHAR(20) | PK | Mirrors relationship_id currently |
| credit_proposal_serial_no | VARCHAR(10) | PK | FK → credit_applications(credit_proposal_serial_no) |
| final_crr_basic_details | DECIMAL(4,1) | | Fallback final_crr; nullable |
| final_pd_basic_details | DECIMAL(6,4) | | Fallback PD; nullable |
| internal_score_card_basic_details | VARCHAR(20) | | GMIS / EXT / No-GMIS; nullable |

### 2.3 multi_ratings

| Column | Data Type | Constraint | Notes |
|--------|-----------|------------|-------|
| relationship_id | VARCHAR(20) | PK/FK | FK → credit_applications(relationship_id) |
| customer_id | VARCHAR(20) | PK | FK → basic_details(customer_id) |
| credit_proposal_serial_no | VARCHAR(10) | PK | FK → credit_applications(credit_proposal_serial_no) |
| final_crr_multi_ratings | DECIMAL(4,1) | | Primary final_crr; nullable (~40% absent) |
| final_pd_multi_ratings | DECIMAL(6,4) | | Primary PD; nullable |
| internal_score_card_multi_ratings | VARCHAR(20) | | Primary scorecard; nullable |

### 2.4 downstream

| Column | Data Type | Constraint | Notes |
|--------|-----------|------------|-------|
| relationship_id | VARCHAR(20) | FK | FK → credit_applications(relationship_id) |
| customer_id | VARCHAR(20) | FK | FK → basic_details(customer_id); no serial key |
| local_customer_id | VARCHAR(20) | | LCL-CC-xxxx; ~60% populated |

## 3. Cardinality Summary

| From Entity | To Entity | Cardinality | Join Condition |
|-------------|-----------|-------------|----------------|
| credit_applications | basic_details | 1 : 1 | relationship_id + credit_proposal_serial_no |
| credit_applications + basic_details | multi_ratings | 1 : 0..1 | relationship_id + customer_id + credit_proposal_serial_no |
| credit_applications + basic_details | downstream | 1 : 0..1 | relationship_id + customer_id (customer-level only) |

## 4. Null Propagation Rules

| Scenario | multi_ratings final_crr | basic_details final_crr | Resolved final_crr | crr_source |
|----------|-------------------------|-------------------------|--------------------|-----------| 
| Both present | 3.5 | 4.0 | 3.5 (multi_ratings wins) | multi_ratings |
| multi_ratings absent | NULL | 4.0 | 4.0 (basic_details fallback) | basic_details |
| Both absent | NULL | NULL | NULL | MISSING |

## 5. Record Inclusion / Exclusion Rules

**Records are included in the final output if and only if all of the following are true:**

1. The row exists in `credit_applications`
2. `app_status = 'A'`
3. `app_proposal_type != 'CN'`
4. It is the most recent (`MAX(app_approval_dt)`) approved proposal for that `relationship_id`
5. A matching row exists in `basic_details` (because the join is INNER)

**NULL values in attributes do NOT cause record exclusion.** `multi_ratings` and `downstream` use LEFT JOIN, so missing rows or NULL values in their attribute columns simply result in NULL in the final output — the record itself is preserved.
