# Business Requirements Document — Credit Risk Data Pipeline

Version 1.0 | March 2026

## 1. Purpose and Scope

This document defines the business requirements and attribute-level specifications for the Credit Risk Data Pipeline. The pipeline consolidates credit proposal, risk rating, and local customer identifier data from four source systems (`credit_applications`, `basic_details`, `multi_ratings`, `downstream`) into a single, analytics-ready output dataset.

The pipeline serves credit risk analysts and reporting teams across India, France, and Germany entities.

## 2. Source Systems Overview

| System | Join Type | Join Keys | Purpose |
|--------|-----------|-----------|---------|
| credit_applications | Base / Filtered | relationship_id + credit_proposal_serial_no | Credit proposals — source of truth for proposal lifecycle |
| basic_details | INNER JOIN | relationship_id + customer_id + credit_proposal_serial_no | Baseline risk ratings — fallback source |
| multi_ratings | LEFT JOIN | relationship_id + customer_id + credit_proposal_serial_no | Primary risk ratings — overrides basic_details where present |
| downstream | LEFT JOIN | relationship_id + customer_id | Local customer ID mapping — customer-level, no proposal granularity |

## 3. credit_applications Filter Logic

Applied to credit_applications **before any joins are performed**:

| Step | Filter | Condition | Rationale |
|------|--------|-----------|-----------|
| 1 | Status filter | `app_status = 'A'` | Only approved proposals are eligible for risk reporting |
| 2 | Latest proposal | `MAX(app_approval_dt) per relationship_id` | One active proposal per relationship — most recent wins |
| 3 | Proposal type exclusion | `app_proposal_type != 'CN'` | Change-in-terms proposals are excluded from the risk output |

## 4. Risk Rating Fallback Logic

`multi_ratings` is the primary source for risk ratings. Where `multi_ratings` records are absent (approximately 40% of proposals, particularly newer 260xxx series), `basic_details` values are used as the fallback.

| Output Column | Resolution Logic | Source Flag | Nullable |
|---------------|------------------|-------------|----------|
| final_crr | COALESCE(final_crr_multi_ratings, final_crr_basic_details) | crr_source | YES — if both NULL |
| final_pd | COALESCE(final_pd_multi_ratings, final_pd_basic_details) | crr_source | YES — if both NULL |
| internal_score_card | COALESCE(internal_score_card_multi_ratings, internal_score_card_basic_details) | crr_source | YES — if both NULL |

## 5. Attribute-Level Specifications

### 5.1 credit_applications — Credit Proposal Table

| Attribute | Description | Data Type | Nullable | Key | Business Rule |
|-----------|-------------|-----------|----------|-----|---------------|
| relationship_id | Unique identifier for the banking relationship | VARCHAR(20) | NO | PK | Root identifier; prefix FR=France, 20x=Germany, 10x=India |
| credit_proposal_serial_no | Serial number of the credit proposal | VARCHAR(10) | NO | PK | Composite PK with relationship_id; format YYMMDD |
| app_status | Current status of the credit application | CHAR(1) | NO | | A=Approved, L=Lapsed, R=Rejected; filter keeps A only |
| app_proposal_type | Type of the credit proposal | VARCHAR(5) | NO | | RN=Renewal, CN=Change in terms, NL=New Loan; CN excluded in pipeline |
| app_approval_dt | Date when the proposal was approved | DATE | YES | | Format DD-MM-YYYY; used to select latest proposal per relationship_id |

### 5.2 basic_details — Baseline Risk Ratings

| Attribute | Description | Data Type | Nullable | Key | Business Rule |
|-----------|-------------|-----------|----------|-----|---------------|
| relationship_id | FK to credit_applications | VARCHAR(20) | NO | FK | Must exist in credit_applications; inner join enforces this |
| customer_id | Customer identifier; mirrors relationship_id currently | VARCHAR(20) | NO | PK | Part of composite PK |
| credit_proposal_serial_no | Serial number of the credit proposal | VARCHAR(10) | NO | PK | Composite PK |
| final_crr_basic_details | Final Credit Risk Rating from basic_details | DECIMAL(4,1) | YES | | Scale 1.0–10.0; lower is better; fallback source when multi_ratings is NULL |
| final_pd_basic_details | Probability of Default from basic_details | DECIMAL(6,4) | YES | | 0.0000–1.0000; correlated with final_crr |
| internal_score_card_basic_details | Scorecard used for basic_details risk assessment | VARCHAR(20) | YES | | GMIS-xxxx=internal India card, EXT-CCxx=external, No-GMIS=unavailable |

### 5.3 multi_ratings — Primary Risk Ratings

| Attribute | Description | Data Type | Nullable | Key | Business Rule |
|-----------|-------------|-----------|----------|-----|---------------|
| relationship_id | FK to credit_applications | VARCHAR(20) | NO | FK | Left join; NULL rows fall back to basic_details values |
| customer_id | Customer identifier | VARCHAR(20) | NO | PK | Part of composite PK |
| credit_proposal_serial_no | Serial number of the credit proposal | VARCHAR(10) | NO | PK | ~40% of rows may be absent (newer proposals) |
| final_crr_multi_ratings | Final Credit Risk Rating from multi_ratings | DECIMAL(4,1) | YES | | Primary final_crr source |
| final_pd_multi_ratings | Probability of Default from multi_ratings | DECIMAL(6,4) | YES | | Primary PD source |
| internal_score_card_multi_ratings | Scorecard used for multi_ratings risk assessment | VARCHAR(20) | YES | | Same taxonomy as basic_details |

### 5.4 downstream — Local Customer ID Mapping

| Attribute | Description | Data Type | Nullable | Key | Business Rule |
|-----------|-------------|-----------|----------|-----|---------------|
| relationship_id | FK to credit_applications | VARCHAR(20) | NO | FK | Left join on relationship_id + customer_id (no serial) |
| customer_id | Customer identifier; join key to main pipeline | VARCHAR(20) | NO | FK | Customer-level join; same local_customer_id applies across all proposals |
| local_customer_id | Local system customer ID assigned by regional entity | VARCHAR(20) | YES | | LCL-IN-xxxx, LCL-FR-xxxx, LCL-DE-xxxx; ~60% populated |

### 5.5 Final Output Dataset

| Attribute | Description | Resolution |
|-----------|-------------|------------|
| relationship_id | Root relationship identifier | From credit_applications |
| customer_id | Customer identifier | From basic_details at inner join |
| credit_proposal_serial_no | Proposal serial number | Latest approved non-CN proposal per relationship_id |
| app_status | Application status | Always A in output |
| app_proposal_type | Proposal type | RN or NL only in final output |
| app_approval_dt | Approval date | Latest per relationship_id |
| final_crr | Resolved Credit Risk Rating | COALESCE(final_crr_multi_ratings, final_crr_basic_details) |
| final_pd | Resolved Probability of Default | COALESCE(final_pd_multi_ratings, final_pd_basic_details) |
| internal_score_card | Resolved scorecard identifier | COALESCE(internal_score_card_multi_ratings, internal_score_card_basic_details) |
| crr_source | Traceability flag for final_crr origin | multi_ratings / basic_details / MISSING |
| local_customer_id | Regional local customer ID | From downstream; NULL where not mapped |

## 6. Geography and Relationship ID Conventions

| Geography | ID Prefix | Example relationship_id | Local ID Format |
|-----------|-----------|-------------------------|-----------------|
| India | 10xxxxx | 1000101 | LCL-IN-xxxx |
| France | FR | FR100201 | LCL-FR-xxxx |
| Germany | 20 | 20100374 | LCL-DE-xxxx |

## 7. Assumptions and Constraints

- Each relationship_id should produce exactly one row in the final output (one latest approved proposal).
- customer_id is structurally identical to relationship_id in the current dataset; this may diverge in future.
- downstream does not carry credit_proposal_serial_no — the local_customer_id is customer-level and applies uniformly across all proposals for that customer.
- Date format in credit_applications is DD-MM-YYYY; the pipeline parses with `dayfirst=True`.
- Approximately 40% of multi_ratings rows are absent, particularly for proposals in the 260xxx series (2026 vintage).
