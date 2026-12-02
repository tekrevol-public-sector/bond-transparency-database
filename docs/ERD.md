# Entity Relationship Diagram

Data model for the Bond Transparency Database (Texas Education Code §45.114).
The diagram renders on GitHub (Mermaid). Field-level definitions are in
[data-dictionary.md](data-dictionary.md).

```mermaid
erDiagram
    ESC_REGION ||--o{ LEA : "serves"
    LEA ||--o{ SUBMISSION : "files"
    FISCAL_YEAR ||--o{ SUBMISSION : "covers"
    SUBMISSION ||--o{ BOND_ELECTION : "reports"
    SUBMISSION ||--o{ BOND_ISSUE : "reports"
    SUBMISSION ||--o{ MO_TAX_ACTION : "reports"
    BOND_ELECTION ||--o{ BOND_ISSUE : "authorizes"
    BOND_ELECTION ||--o{ BOND_PROJECT : "lists"
    BOND_ISSUE ||--o{ PROCEEDS_ENTRY : "accounts for"
    BOND_PROJECT ||--o{ PROCEEDS_ENTRY : "is paid by"
    SUBMISSION ||--o{ VALIDATION_FINDING : "raises"
    VALIDATION_RULE ||--o{ VALIDATION_FINDING : "defines"
    LEA ||--o{ CORRECTION_REQUEST : "is subject of"
    USER_ACCOUNT ||--o{ SUBMISSION : "certifies"
    USER_ACCOUNT ||--o{ CORRECTION_REQUEST : "reviews"
    LEA ||--o{ USER_ACCOUNT : "employs submitters"
    USER_ACCOUNT ||--o{ AUDIT_EVENT : "performs"

    ESC_REGION {
        int region_number PK "1-20"
        string name
        string headquarters_city
    }
    LEA {
        string cdn PK "6-digit county-district number"
        string name
        string lea_type "district | charter"
        int esc_region FK
        string county
        decimal latitude
        decimal longitude
        bool active
    }
    FISCAL_YEAR {
        int fy PK "state FY, e.g. 2025 = Sep 1 2024 - Aug 31 2025"
        int tax_year "fy - 1"
        date collection_opens
        date collection_closes
    }
    SUBMISSION {
        int id PK
        string cdn FK
        int fy FK
        string status "draft | submitted | accepted | returned"
        int certified_by FK
        datetime certified_at
    }
    BOND_ELECTION {
        int id PK
        int submission_id FK
        date election_date "May or November"
        string proposition_label
        text ballot_language
        decimal principal_amount
        decimal projected_is_rate "per $100 valuation"
        int votes_for
        int votes_against
        string result "passed | failed | pending"
    }
    BOND_ISSUE {
        int id PK
        int submission_id FK
        int election_id FK "null for charter bonds"
        date issue_date
        decimal par_amount
        decimal is_rate_increase "per $100 valuation"
    }
    BOND_PROJECT {
        int id PK
        int election_id FK
        string name
        string project_type "new | renovation | technology | land | other"
        decimal budget
        decimal estimated_cost
        string funding_sources
        decimal size_sq_ft
    }
    PROCEEDS_ENTRY {
        int id PK
        int issue_id FK
        int project_id FK
        string fasrg_fund "3-digit fund code"
        string fasrg_function "2-digit function code"
        string fasrg_object "4-digit object code"
        decimal amount
        text description
    }
    MO_TAX_ACTION {
        int id PK
        int submission_id FK
        decimal proposed_rate
        decimal adopted_rate
        text ballot_language "VATRE only"
        date election_date "VATRE only, November"
        int votes_for
        int votes_against
        string result
    }
    VALIDATION_RULE {
        string code PK
        string severity "warning | error"
        string field
        text message
        decimal threshold "TEA-supplied value"
    }
    VALIDATION_FINDING {
        int id PK
        int submission_id FK
        string rule_code FK
        string record_ref
        bool acknowledged
    }
    CORRECTION_REQUEST {
        int id PK
        string cdn FK
        int fy
        string field_path
        text proposed_value
        text justification
        string status "open | accepted | rejected"
        int reviewed_by FK
    }
    USER_ACCOUNT {
        int id PK
        string email
        string role "submitter | tea_reviewer | tea_admin"
        string cdn FK "submitters only"
        bool mfa_enabled
    }
    AUDIT_EVENT {
        int id PK
        int user_id FK
        string action
        string entity
        string entity_id
        datetime at
    }
```

## Design notes
- **CDN is the natural key** for LEAs, matching TEA's existing identifier.
- **Fiscal year and tax year are both stored** so the public site can label FY2025 as TY2024, which is a known source of user confusion.
- **Charter bonds have no election**, so `BOND_ISSUE.election_id` is nullable; charter proceeds must carry FASRG fund/function/object codes.
- **Overlapping collections** (data lag) are handled by allowing one submission per LEA per FY, with any number of collection windows.
- **Validation rules are data**, not code: TEA staff maintain thresholds (for example, maximum tax rates) without a release.
