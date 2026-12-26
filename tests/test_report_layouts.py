"""Synthetic regressions only, no customer data."""
import tempfile
import unittest
from pathlib import Path
from hashlib import sha256
from openpyxl import Workbook, load_workbook
from sheetshield import sanitize, scan

class ReportLayouts(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.base=Path(self.t.name)
    def run_sheet(self,w):
        src=self.base/"synthetic.xlsx"; dst=self.base/"output.xlsx"
        w.save(src)
        before=sha256(src.read_bytes()).digest()
        result=sanitize(src,dst)
        self.assertEqual(before,sha256(src.read_bytes()).digest())
        return load_workbook(dst),result
    def test_metadata_across_visible_sheets(self):
        w=Workbook(); a=w.active; b=w.create_sheet()
        for ws in (a,b):
            ws["B2"]="CLIENT REPORT"
            ws["B7"]="Client ID";ws["C7"]="SYN123"
            ws["B8"]="Client Name";ws["C8"]="Synthetic Person"
            ws["B9"]="PAN";ws["C9"]="ABCDE1234F"
            ws["A12"]="Amount";ws["B12"]=9500
        hidden=w.create_sheet();hidden.sheet_state="hidden";hidden["A1"]="hidden"
        out,r=self.run_sheet(w)
        self.assertEqual(len(out.worksheets),2)
        self.assertEqual(r["findings"]["NAME"],2)
        for coord,kind in (("C7","IDENTIFIER"),("C8","NAME"),("C9","PAN")):
            self.assertTrue(out.worksheets[0][coord].value.startswith("["+kind+"_"))
            self.assertEqual(out.worksheets[0][coord].value,out.worksheets[1][coord].value)
        self.assertEqual(out.worksheets[0]["B12"].value,9500)
    def test_repeated_later_headers_and_tan_pan(self):
        w=Workbook();a=w.active
        a.append(["REPORT"])
        a.append(["Name of the Deductor","TAN / PAN","TDS deducted","Gross Receipts"])
        a.append(["Synthetic Company","ABCD12345F",500,5000])
        a.append(["Total",None,500,5000])
        a.append(["Name of the Deductor","TAN / PAN","TDS deducted","Gross Receipts"])
        a.append(["Synthetic Company","ABCDE1234F",600,6000])
        out,r=self.run_sheet(w);s=out.active
        self.assertEqual(r["findings"]["TAN"],1)
        self.assertEqual(r["findings"]["PAN"],1)
        self.assertEqual(s["A3"].value,s["A6"].value)
        self.assertEqual(s["A4"].value,"Total")
        self.assertEqual(s["D6"].value,6000)
        self.assertEqual(s["B5"].value,"TAN / PAN")
    def test_merged_and_mixed_metadata_financial_value_unchanged(self):
        w=Workbook();a=w.active;a["A1"]="REPORT"
        a.merge_cells("B2:C2");a["B2"]="Name";a["D2"]="Synthetic Person"
        a["A3"]="Client ID";a["B3"]="SYN99";a["C3"]="Amount";a["D3"]=7500
        out,r=self.run_sheet(w);s=out.active
        self.assertTrue(s["D2"].value.startswith("[NAME_"))
        self.assertTrue(s["B3"].value.startswith("[IDENTIFIER_"))
        self.assertEqual(s["D3"].value,7500)
    def test_metadata_inside_one_cell_and_structured_reference(self):
        w=Workbook();a=w.active
        a["A1"]="Export"
        a["A2"]="Client name: Synthetic Person"
        a["A3"]="Synthetic Person (ABCDE1234F)"
        a["B3"]=1234
        out,r=self.run_sheet(w);s=out.active
        first=s["A2"].value.split(": ",1)[1]
        self.assertTrue(first.startswith("[NAME_"))
        self.assertIn(first,s["A3"].value)
        self.assertNotIn("ABCDE1234F",s["A3"].value)
        self.assertEqual(s["B3"].value,1234)
    def test_vertical_metadata_and_unclassified_warning(self):
        w=Workbook();a=w.active
        a["A1"]="report"
        a["B2"]="Client code"
        a["B3"]="SYNTHETIC-ID"
        a["C4"]="Unknown private-style narrative"
        out,r=self.run_sheet(w);s=out.active
        self.assertTrue(s["B3"].value.startswith("[IDENTIFIER_"))
        self.assertGreater(r["warnings"]["UNCLASSIFIED_TEXT_CELLS_REVIEW"],0)
        self.assertTrue(r["review_required"])
    def test_unknown_header_and_formulas(self):
        w=Workbook();a=w.active
        a.append(["Name","Custom reference","Amount"])
        a.append(["Synthetic Person","SYN-SECRET",101])
        a["C3"]="=C2*2"
        out,r=self.run_sheet(w);s=out.active
        self.assertTrue(s["A2"].value.startswith("[NAME_"))
        self.assertEqual(s["C2"].value,101)
        self.assertIsNone(s["C3"].value)
        self.assertGreater(r["warnings"]["UNKNOWN_TABLE_HEADER_COLUMNS_REVIEW"],0)
        self.assertTrue(r["review_required"])
    def test_csv_repeated_header_and_metadata(self):
        src=self.base/"synthetic.csv";dst=self.base/"out.csv"
        src.write_text("REPORT,,,,\nName,TAN/PAN,Amount,Tax,Date\nSynthetic Person,ABCD12345F,45,5,2026-01\nName,TAN/PAN,Amount,Tax,Date\nSynthetic Person,ABCDE1234F,65,7,2026-02\nClient ID,SYN200,,,\n",encoding="utf-8")
        r=sanitize(src,dst)
        out=dst.read_text("utf-8-sig")
        self.assertNotIn("Synthetic Person",out);self.assertNotIn("ABCD12345F",out);self.assertNotIn("SYN200",out)
        self.assertIn(",45,5,2026-01",out)
        self.assertEqual(r["findings"]["TAN"],1)
        self.assertTrue(r["review_required"])

if __name__=="__main__": unittest.main()
