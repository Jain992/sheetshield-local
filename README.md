# SheetShield Local

> **Safety advisory for v0.1:** Older versions may miss fields in multi-row reports and non-first-row headers. Review every output before sharing. No output is guaranteed anonymous.

**Check a spreadsheet before you share it with AI.** A local-first, open-source project for finance teams, accountants and developers who work with tabular data. It produces a new review copy; your original stays intact.

> Alpha release (0.1.0). This is a data-minimization helper, not a guarantee of anonymous or safe data. Always review the result; never share confidential material without authorization.

## Why this exists

Spreadsheets often contain more data than the question we intend to ask: personal identifiers, hidden columns or sheets, comments, external references and formulas. Copying just the visible cells is not always a reliable privacy workflow. SheetShield offers a small, auditable preflight and a **values-only** export, with India-focused ID patterns alongside common international identifiers.

## Try with synthetic data

Python 3.10+ is required. Clone or download the repository; from its root:

    python -m pip install .
    sheetshield scan examples/demo.csv
    sheetshield sanitize examples/demo.csv demo-masked.csv --report demo-report.json

You can also use it as a desktop application (requires Python with Tk support):

    sheetshield-gui

Select the file, add any extra sensitive column headers, click **Scan file**, then **Create masked copy**. Review the export yourself before sharing.

## What v0.1 does

- Supports UTF-8 CSV and XLSX input (not XLS, XLSM, or password-protected files).
- Uses pattern rules for PAN/GSTIN-shaped values, Aadhaar/IBAN/SSN/phone **candidates**, and email addresses. Pattern matches are not official ID validation.
- Masks whole columns when first-row headers match known sensitive categories such as name, bank account, address, email, mobile, birth date or password. Add your own columns using repeatable --mask-column.
- Produces consistent opaque tokens for identical values in the same category within one run; a new random key is used each run. No reverse map or key is persisted. Neither semantic nor statistical anonymization is guaranteed.
- Rebuilds XLSX from visible sheet/row/column values in a new workbook, with generic sheet names. Removes formulas, comments, hyperlinks, chart objects, multimedia, embedded objects, pivot caches, external links, and original metadata by not copying those structures. Formula-like text is neutralized with an apostrophe prefix.
- Counts-only JSON report: no cell values, source file paths, or source sheet names. Treat counts as potentially sensitive too.
- Refuses an existing output path, unsupported file types, unsafe archive entries, and files beyond explicit limits. No web requests, tracking, upload, API key, or login required after installing dependencies.

### Python API

    from sheetshield import scan, sanitize

    report = scan("sample.xlsx", extra_columns=["Private reference"])
    report = sanitize("sample.xlsx", "sample-masked.xlsx",
                      extra_columns=["Private reference"])
    print(report["findings"])

### Design and limitations

- Only the **first row** is considered the header. Use simple table-style exports or add sensitive column labels before processing. Names or addresses embedded in arbitrary prose, unusual identifiers, numeric values under unknown headers, and indirect identifiers may be missed. Date/amount information and other unmasked values remain. Consistent tokens preserve correlations and can increase reidentification risk. Review them.
- Phone/ID detection may mask non-sensitive values, and formula-like negative numbers represented as text may be prefixed with an apostrophe. Use test files to evaluate your schema. Formulas and hidden sheets are deliberately not retained, so this is for sharing a reduced data extract, not producing a faithful copy of an accounting workbook.
- XLSX input is limited to 20 MiB compressed, 100 MiB expanded, 25 MiB per archive entry, 1,500 entries, 100 sheets, 2,048 columns and 250,000 cells. UTF-8 CSV input is limited to 20 MiB and 250,000 cells/2,048 columns.
- Unsupported file types, images and embedded objects are not inspected for personal data. They are not transferred into the newly generated workbook. The resulting data may still identify individuals. There is no automatic upload or "safe to share" certification.
- Do not send real financial or customer information in issue reports. Use synthetic examples only.

## Tests

    python -m pip install .
    python -m unittest discover -s tests -v

CI is configured for Python 3.10 and 3.12 on Windows, macOS and Linux. Local tests are not a security audit.

## Contributing

Start with a reproducible synthetic fixture and a clear description of the behavior. Useful contributions: new regional detector profiles, test cases, file-format hardening and desktop accessibility. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

MIT licensed; see [LICENSE](LICENSE). No affiliation with tax departments or AI providers is claimed.
