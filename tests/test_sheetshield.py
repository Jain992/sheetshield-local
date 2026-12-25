import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from sheetshield import scan, sanitize, ShieldError

class ShieldTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.root)
    def csv(self, name, rows):
        path = self.root / name
        with path.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(rows)
        return path
    def test_csv_values_headers_formula_neutralization(self):
        input = self.csv("in.csv", [
            ["Client name","Memo","Amount","internalRef","PAN"],
            ["Synthetic Person","Contact demo@example.invalid; GSTIN 99ZZZZZ0000Z1Z0","500.25","internal-test-ref","ZZZZZ0000Z"],
            ["Synthetic Person","Aadhaar candidate 2222 0000 0000","600.00","internal-test-ref","ZZZZZ0000Z"],
            ["Second Synthetic"," =1+1","-100","other", ""],
        ])
        before = hashlib.sha256(input.read_bytes()).digest()
        output = self.root / "clean.csv"
        report = sanitize(input, output, extra_columns=["internalRef"])
        with output.open(encoding="utf-8-sig", newline="") as f:
            data = list(csv.reader(f))
        self.assertEqual(data[1][0], data[2][0])
        self.assertEqual(data[1][3], data[2][3])
        self.assertEqual(data[1][2], "500.25")
        self.assertTrue(data[3][1].startswith("'"))
        self.assertEqual(report["findings"]["GSTIN"], 1)
        self.assertEqual(report["findings"]["AADHAAR_CANDIDATE"], 1)
        self.assertEqual(report["rows_included"], 3)
        for s in ["Synthetic Person","demo@example.invalid","99ZZZZZ0000Z1Z0","ZZZZZ0000Z","internal-test-ref"]:
            self.assertNotIn(s, output.read_text(encoding="utf-8-sig"))
            self.assertNotIn(s, json.dumps(report))
        self.assertEqual(hashlib.sha256(input.read_bytes()).digest(), before)
    def test_csv_scan_no_file_written_and_report_private(self):
        p = self.csv("x.csv", [["email"], ["synthetic@example.invalid"]])
        self.assertEqual(scan(p)["findings"], {"CONTACT": 1})
        self.assertEqual(list(self.root.iterdir()), [p])
    def test_xlsx_rebuild(self):
        p = self.root / "input.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "PRIVATE SHEET TITLE"
        wb.properties.creator = "PRIVATE AUTHOR"
        ws.append(["Bank account number","Amount","Notes","Hidden column"])
        ws.append([123400000001, 250.75, "demo@example.invalid", "PRIVATE HIDDEN COL"])
        ws["B2"].comment = Comment("PRIVATE COMMENT", "Someone")
        ws["C2"].hyperlink = "https://example.invalid/private-hidden-link"
        ws.append([123400000001, "=1+1", "clean", "dummy"])
        ws.append(["PRIVATE HIDDEN ROW", 3, "x", "dummy"])
        ws.row_dimensions[4].hidden = True
        ws.column_dimensions["D"].hidden = True
        hidden = wb.create_sheet("PRIVATE HIDDEN SHEET")
        hidden.sheet_state = "hidden"
        hidden["A1"] = "PRIVATE HIDDEN CONTENT"
        wb.save(p); wb.close()
        target = self.root / "masked.xlsx"
        before = p.read_bytes()
        report = sanitize(p, target)
        out = load_workbook(target, data_only=False)
        try:
            self.assertEqual(out.sheetnames, ["Sheet_01"])
            sh = out.active
            self.assertEqual(sh["A2"].value, sh["A3"].value)
            self.assertEqual(sh["B2"].value, 250.75)
            self.assertIsNone(sh["B3"].value)
            self.assertEqual(sh.max_column, 3)
            self.assertEqual(sh.max_row, 3)
            self.assertIsNone(sh["B2"].comment)
            self.assertIsNone(sh["C2"].hyperlink)
        finally:
            out.close()
        self.assertEqual(before, p.read_bytes())
        with ZipFile(target) as z:
            all_text = b"".join(z.read(i) for i in z.namelist())
        for forbidden in (b"PRIVATE", b"123400000001", b"demo@example.invalid", b"example.invalid/private-hidden-link"):
            self.assertNotIn(forbidden, all_text)
        self.assertEqual(report["warnings"]["HIDDEN_SHEET_OMITTED"], 1)
        self.assertEqual(report["findings"]["FORMULA_REMOVED"], 1)
    def test_no_overwrite(self):
        p = self.csv("in.csv", [["email"],["synthetic@example.invalid"]])
        existing = self.csv("exists.csv", [["keep"]])
        before = existing.read_bytes()
        with self.assertRaises(ShieldError):
            sanitize(p,p)
        with self.assertRaises(ShieldError):
            sanitize(p,existing)
        self.assertEqual(existing.read_bytes(), before)
    def test_ragged_csv_refused(self):
        p = self.csv("ragged.csv", [["A","B"],["a"]])
        target = self.root / "bad.csv"
        with self.assertRaises(ShieldError):
            sanitize(p,target)
        self.assertFalse(target.exists())
    def test_archive_refuses_dtd(self):
        p = self.root / "evil.xlsx"
        with ZipFile(p,"w") as z:
            z.writestr("xl/workbook.xml", "<!DOCTYPE x [<!ENTITY e 'test'>]><x>&e;</x>")
        with self.assertRaises(ShieldError):
            scan(p)
    def test_cli(self):
        p = self.csv("in.csv", [["name","balance"],["Test Person", "10"]])
        o = self.root / "out.csv"
        result = subprocess.run([sys.executable, "-m", "sheetshield", "sanitize", str(p), str(o)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(o.exists())
        self.assertNotIn("Test Person", result.stdout + result.stderr + o.read_text())
    def test_pseudonyms_differ_across_runs(self):
        p = self.csv("in.csv", [["name"],["Test Person"]])
        a, b = self.root/"a.csv", self.root/"b.csv"
        sanitize(p,a);sanitize(p,b)
        self.assertNotEqual(a.read_bytes(), b.read_bytes())

if __name__ == "__main__":
    unittest.main()
