# CellCurtain Local (formerly SheetShield Local)

**0.2.0rc1 — experimental alpha pre-release, not production-ready.** This is an alpha data-minimization helper, not an anonymization certificate, a compliance guarantee, a security audit, or a substitute for professional review. Any exported spreadsheet can contain personal or confidential data, including residual identifying values and indirect identifiers. Treat every output as PRIVATE REVIEW ONLY. Do not send it to AI, another person, or a public repository until authorized and reviewed.

CellCurtain Local is the display brand. The existing sheetshield-local Python package, sheetshield import/CLI, and repository URL are retained for compatibility. No registration or worldwide trademark clearance is claimed. No affiliation with Microsoft, Excel, tax authorities, OpenAI, Anthropic, Cursor, or other vendors is claimed. Third-party names are descriptive only.

> **Safety advisory for v0.1:** Older versions may miss fields in multi-row reports and non-first-row headers. Review every output before sharing. No output is guaranteed anonymous.

**Mask sensitive spreadsheet data before sharing with AI.**

## What it does

The tool makes a separate, values-only CSV or XLSX review copy. It never overwrites the input, uses no account, API, tracking or network call, and rebuilds XLSX without copying hidden sheets, hidden rows and columns, live formulas, comments, hyperlinks, embedded content, charts, images, or original document metadata. Sheet names become generic. Numeric financial values are retained unless identified as sensitive or matched by a detector. The result is not intended as a complete accounting workbook.

This pre-release recognizes conventional headers, many repeated/later headers, sparse horizontal and vertical label/value reports, merged label extents, inline labels, and structured name/reference strings containing a PAN/TAN/GSTIN-shaped value. It has substantially expanded exact header aliases for Indian tax/registration identifiers (including TAN, FTIN, GSTIN, PAN, PT, PTRC, PTEC, ESI/ESIC, PF/EPFO, UAN, and Aadhaar), names and personal attributes, contact/address fields, identity documents, bank/account/routing fields, and common foreign tax identifier labels. The pattern rules are **not** validation of real government IDs. International TIN formats differ by jurisdiction: see [OECD TIN resources](https://www.oecd.org/en/networks/global-forum-tax-transparency/resources/aeoi-implementation-portal/tax-identification-numbers.html). No worldwide exhaustive coverage is claimed.

Unclassified/ambiguous cells and context receive counts-only review flags. Flags may include ordinary financial amounts and legitimate non-identifying descriptions. No zero-warning pattern proves anonymity. Pseudonyms are consistent by category within one run; a new random key is used in each run and not saved. Correlations remain and may permit reidentification.

## Local quickstart

Requires Python 3.10+ and openpyxl 3.1.5-compatible 3.x for XLSX. Dependencies must be obtained separately from authorized trusted sources. No dependencies are bundled.

From this locally extracted folder, with Python dependencies already installed:

    python -m pip install --no-index --no-build-isolation --no-deps .
    sheetshield scan docs/synthetic-before.xlsx
    sheetshield sanitize docs/synthetic-before.xlsx synthetic-review.xlsx --report synthetic-audit.json

Or run the engine directly from the extracted source with the source directory on Python's module path. Install only if authorized to install software; no cloud service is required.

Desktop interface:

    sheetshield-gui

Select the file, add known additional sensitive column headings, scan, create a separate review copy, and inspect it yourself. For an unknown exact header, supply repeatable `--mask-column "Internal reference"`. Never put true cell values in support requests.

## Sample and test results

The demo page and its downloadable sample files contain **fictional data only**, including deliberately non-valid sample ID values, reserved contact examples and placeholder credentials. The synthetic fixture tests 87 explicitly labeled sensitive fields across six regional/financial tables, with a seventh report-layout sheet and an eighth intentionally hidden sheet. The processed sample preserves the seven visible sheets and tokenizes all 87 labeled fields; 18/18 ordinary financial/date table fields remain unchanged. A deliberately unknown value remains visible and is flagged for review. This demonstrates tested behavior, not universal coverage.

    python -m unittest discover -s tests -v

16 tests passed locally on Python 3.12.16, openpyxl 3.1.5, et-xmlfile 2.0.0. The exact candidate engine and 16-test suite passed the six-platform [isolated CI check](https://github.com/Jain992/sheetshield-local/actions/runs/51915147336): Windows, macOS and Ubuntu on Python 3.10 and 3.12. The GUI callbacks were tested using synthetic files with simulated local dialogs; real visual desktop testing remains pending. This is not a security audit.

## Limitations and safe use

- Use lawful, authorized inputs only. Verify privacy, employment, confidentiality, contractual, institutional and applicable data protection requirements yourself. Do not use the tool to evade those requirements.
- Only XLSX and UTF-8 CSV supported. No encrypted XLSX, XLS, XLSM or PDFs. Some uncommon structures, names in unstructured narrative, alternate IDs, or unknown layouts can remain. Always inspect the output locally and add explicit masking or manual redaction where needed.
- Generic labels/IDs are matched heuristically. Detection can miss sensitive data or mask innocent strings. Unknown text/numeric/date flags remind you to review; they are not precise diagnoses. Data types, row placement, correlations, numeric codes, and dates may still identify someone.
- Limits: 20 MiB input, 100 MiB expanded XLSX, 25 MiB per archive part, 1,500 archive entries, 100 sheets, 2,048 columns, 250,000 cells. Formulas are blanked, not calculated. The result is intended for review, never as the sole copy or as a faithful accounting/tax record. Retain secure backups; independently reconcile any derived numbers.
- The tool is not a malware sandbox. Treat external files as untrusted, keep your OS and dependencies updated, and operate on an appropriately isolated authorized machine.
- See [Use and risk notice](USE_AND_RISK_NOTICE.md), [Security policy](SECURITY.md) and [Third-party notices](THIRD_PARTY_NOTICES.md). Open-source source code is MIT-licensed as provided in [LICENSE](LICENSE), with legal limits only to the extent permitted by applicable law. No legal, tax, investment or professional advice is given.

## Contributing

Use only artificial fixtures or publicly licensed synthetic examples, no real client or employee records. See [CONTRIBUTING.md](CONTRIBUTING.md). Issues or public screenshots must not contain confidential information.
