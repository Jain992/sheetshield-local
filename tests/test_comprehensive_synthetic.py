import importlib.util
import pathlib
import re
import tempfile
import unittest
from openpyxl import load_workbook
from sheetshield import sanitize

example=pathlib.Path(__file__).resolve().parents[1]/"examples"/"generate_synthetic_workbook.py"
spec=importlib.util.spec_from_file_location("synthetic_example",example)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
TOKEN=re.compile(r"\[[A-Z_]+_[0-9a-f]{16}\]")
class TestComprehensiveSynthetic(unittest.TestCase):
    def test_comprehensive_table_coverage_and_report_layout(self):
        with tempfile.TemporaryDirectory() as d:
            source=pathlib.Path(d)/"sample.xlsx";dest=pathlib.Path(d)/"review.xlsx"
            module.generate(source)
            r=sanitize(source,dest)
            a=load_workbook(source);b=load_workbook(dest)
            self.assertEqual(len(b.worksheets),len(module.GROUPS)+1)
            count=0
            for i,(_,fields) in enumerate(module.GROUPS):
                orig,out=a.worksheets[i],b.worksheets[i]
                for j,(header,_) in enumerate(fields,1):
                    self.assertEqual(orig.cell(2,j).value,out.cell(2,j).value,header)
                    self.assertRegex(out.cell(3,j).value,TOKEN,header)
                    self.assertNotEqual(orig.cell(3,j).value,out.cell(3,j).value,header)
                    count+=1
                for j in range(len(fields)+1,len(fields)+1+len(module.FIN)):
                    self.assertEqual(orig.cell(3,j).value,out.cell(3,j).value)
            sheet=b.worksheets[-1]
            self.assertRegex(sheet["C2"].value,TOKEN)
            self.assertRegex(sheet["B3"].value,TOKEN)
            self.assertNotIn("ZZZZZ0000Z",sheet["A4"].value)
            self.assertNotIn("Synthetic Person Alpha",sheet["A5"].value)
            self.assertRegex(sheet["A7"].value,TOKEN)
            self.assertEqual(sheet["D3"].value,250)
            self.assertEqual(sheet["C8"].value,345)
            self.assertEqual(sheet["C10"].value,12)
            self.assertEqual(sheet["C12"].value,34)
            self.assertEqual(sheet["C13"].value,None)
            self.assertEqual(sheet["B8"].value,"DEMO-UNKNOWN-DO-NOT-EXPOSE")
            self.assertGreater(r["warnings"]["UNCLASSIFIED_TEXT_CELLS_REVIEW"],0)
            self.assertTrue(r["review_required"])
            self.assertGreater(count,80)
