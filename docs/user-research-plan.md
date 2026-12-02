# User research plan

How we would bring LEA submitters, TEA staff and the public into the design of
the Bond Transparency Database, and how findings change the product.

## Users and what we need to learn
| Group | Who | Key questions |
|---|---|---|
| LEA submitters | District CFOs, business managers, charter finance staff | Where does each data element live today (board minutes, canvass reports, bond counsel, auditor)? Which items are hardest to find or arrive late? Can they work from an Excel template? |
| TEA program staff | School finance and data staff | Which validations catch real mistakes? What reports does TEA need for the Legislature and for public requests? How are corrections approved? |
| Public users | Taxpayers, journalists, school board members, researchers | Do they search by district name, county or region? Do they understand I&S vs M&O and FY vs tax year? What do they want to download? |

## Methods and timing
| When | Method | Participants | Output |
|---|---|---|---|
| Weeks 1-3 (Requirements & Data Dictionary deliverable) | Stakeholder interviews; contextual inquiry with LEA staff on their own records | 8-10 LEAs across ESC regions, sizes and district/charter; TEA staff | Journey map; data-source matrix; first data dictionary |
| Weeks 3-6 | Usability tests of clickable survey prototype and template | 6-8 LEA submitters (remote, moderated) | Prioritized issues; revised survey graph |
| Weeks 4-8 (Pilot deliverable) | Pilot with 6-10 LEAs submitting real data | Pilot LEAs | Validation-rule tuning; help content; FAQ |
| Weeks 6-10 | Public-site usability tests and a short first-click test | 8 public users including a screen-reader user | Search and labeling fixes |
| Ongoing | Help desk tagging, analytics, annual post-collection survey | All LEAs | Quarterly improvement backlog |

## Accessibility in research
Every round includes at least one participant using assistive technology. We
test keyboard-only use and screen readers (NVDA, VoiceOver) against WCAG 2.1 AA.

## How findings reach the product
Each finding becomes a Jira item linked to its evidence, rated by severity and
frequency, and reviewed with TEA in sprint review. We report what changed
because of research in each monthly status report.

## Design artifacts in this repository
- `docs/ERD.md`: data model
- `app/survey.py`: survey branching graph (reviewable by non-developers)
- `app/templates/`: accessible page patterns used for testing
