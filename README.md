# Bond Transparency Database: working prototype

An open-source prototype of a statewide school bond, tax and capital project
transparency system, as described in Texas Education Code §45.114 (SB 843,
89th Legislature).

It was built by TekRevol (Tekrevol LLC, Austin, TX) as a code sample for
TEA RFO 701-26-015. It shows how we structure data, validation, the
LEA survey, the public site and tests. **All data in this repository is
synthetic sample data.** LEA names, CDNs and figures are invented and do not
describe any real district or charter school.

## What it does
| Capability | Where |
|---|---|
| Data model (ERD) and data dictionary | `docs/ERD.md`, `docs/data-dictionary.md` |
| Branching LEA survey (district vs charter; yes/no paths) | `app/survey.py` |
| "Special warnings" validation, with thresholds held as data | `app/rules.py` |
| Excel/CSV template upload for bonds and proceeds (FASRG-coded) | `app/importers.py` |
| Public search by name, CDN, ESC region; map; LEA detail | `app/main.py`, `app/templates/` |
| Report generation by geography (CSV) | `/reports/...` |
| Correction-request workflow with reviewer decision and audit trail | `app/main.py` |
| Submitter sign-in and roles | `app/auth.py` |

## Run it
```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m app.seed            # loads synthetic sample data into bond.db
uvicorn app.main:app --reload # http://127.0.0.1:8000
pytest                         # unit and integration tests
```

Sample sign-ins (local only): `submitter@example.org` and `reviewer@example.org`,
password `prototype-only`.

## Licence
MIT. See `LICENSE`. The production system would be owned by TEA and could be
released to the public domain.
