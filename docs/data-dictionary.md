# Data dictionary (draft)

Statutory source for each element: Texas Education Code §45.114. Rates are in
dollars per $100 of taxable value. FY = Texas state fiscal year (Sep 1 to Aug 31);
tax year = FY minus 1.

## LEA
| Field | Type | Required | Notes |
|---|---|---|---|
| cdn | 6-digit text | Yes | County-district number; primary key |
| name | text | Yes | As listed in TEA's directory |
| lea_type | district / charter | Yes | Drives the survey path |
| esc_region | 1-20 | Yes | Education Service Center region |
| latitude, longitude | decimal | Yes | Central office location, for the map |

## Bond election (districts only) — §45.114(b)(1)
| Field | Type | Required | Validation |
|---|---|---|---|
| election_date | date | Yes | Warning if not May or November |
| proposition_label | text | Yes | e.g. "A" |
| ballot_language | text | Yes | Exact language of the ballot proposition |
| principal_amount | money | Yes | |
| projected_is_rate | rate | Yes | Warning above TEA threshold; error if negative |
| votes_for, votes_against | integer | When decided | Error if missing or inconsistent with result |
| result | passed / failed / pending | Yes | |

## Bond project — §45.114(b)(1)(D), (F)
| Field | Type | Required | Notes |
|---|---|---|---|
| name | text | Yes | |
| project_type | new / renovation / technology / land / other | Yes | |
| budget | money | Yes | |
| estimated_cost | money | No | |
| funding_sources | text | Yes | Bond proceeds, other funds |
| size_sq_ft | number | No | Facility size |

## Bond issue and use of proceeds — §45.114(b)(1)(E), (G); charters (b)(2)
| Field | Type | Required | Validation |
|---|---|---|---|
| issue_date | date | Yes | |
| par_amount | money | Yes | Proceeds cannot exceed par |
| is_rate_increase | rate | Districts | I&S increase from the issue |
| fasrg_fund / function / object | 3 / 2 / 4 digits | Yes | FASRG coding (required for charters) |
| amount | money | Yes | Greater than zero |
| description | text | Yes | Project or purpose |

## M&O tax action (districts) — §45.114(b)(3)
| Field | Type | Required | Validation |
|---|---|---|---|
| proposed_rate | rate | Yes | Warning above TEA threshold |
| adopted_rate | rate | When adopted | |
| ballot_language | text | If VATRE | |
| election_date | date | If VATRE | Error if not November |
| votes_for, votes_against, result | | If VATRE | Same checks as bond elections |

## Correction request
| Field | Type | Notes |
|---|---|---|
| cdn, fy, field_path | | What is wrong |
| proposed_value, justification | text | Requester's correction and source |
| status | open / accepted / rejected | Set by a TEA reviewer; every decision is audited |
