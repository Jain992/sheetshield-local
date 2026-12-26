# CellCurtain Local 0.2.0rc1 — experimental pre-release

Display brand: CellCurtain Local (formerly SheetShield Local). Existing Python module, package name, command and GitHub URL remain compatible.

## Changes
- Recognize many later/repeated table headers, sparse horizontal metadata including merged labels and mixed financial values, vertical metadata, and inline label/value fields.
- Add TAN pattern detection, combined tax-ID headers, broader Indian/international tax/contact/account/person field aliases, and structured entity-name plus parenthesized tax-ID masking.
- Counts-only review warnings for unknown, unclassified, and ambiguous fields; no claim of anonymity.
- Maintain offline operation, no overwrites, per-run pseudonyms, hidden content omission and formula removal.
- Add a comprehensive fictional workbook generator and validation tests; no real input data bundled.
- Strengthen risk, dependency, copyright-use, and lawful-use notices.

## Quality gate
16 automated tests passed locally, including original 8 and 8 new tests. The exact candidate engine and 16-test suite passed all 6 jobs of isolated CI run https://github.com/Jain992/sheetshield-local/actions/runs/51915147336 (Windows, macOS, Ubuntu, Python 3.10/3.12). GUI callback testing with fictional data passed; actual visual desktop testing remains pending. A comprehensive fictional input/output pair is included. No real customer data or private results are distributed.

## Upgrade
Retain originals, back up files, install trusted Python/openpyxl dependencies locally, install the pre-release wheel from the verified official release, rerun the tool on earlier review copies' originals, and manually inspect new outputs. Earlier outputs should not be relied on as anonymous.

## v0.1 advisory
Version 0.1's header rules used the first row only. Report-style spreadsheets whose sensitive details are listed in subsequent rows can therefore retain client names, IDs and other details, even when recognized tax IDs were masked. Please do not share old or new outputs without inspecting for such information. The 0.2.0rc1 pre-release improves many known layouts; Older versions may miss fields in multi-row reports and non-first-row headers. Review every output before sharing. No output is guaranteed anonymous.
