"""Temporary test-branch harness: exercise the proposed core without changing main or release artifacts.

The source archive beside this file contains only candidate Python source, synthetic
fixture generator, and regression tests. It uses legacy display branding until
the separate candidate release is explicitly approved. No client files are included.
"""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import os
import subprocess
import sys
import tempfile
import unittest

class TestUnreleasedCoreCandidate(unittest.TestCase):
    def test_full_candidate_suite(self):
        archive=Path(__file__).resolve().with_name("candidate-regression-source.zip")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with ZipFile(archive) as z:
                expected={"src/sheetshield/core.py","src/sheetshield/cli.py","src/sheetshield/gui.py","src/sheetshield/__init__.py","src/sheetshield/__main__.py","tests/test_sheetshield.py","tests/test_report_layouts.py","tests/test_comprehensive_synthetic.py","examples/generate_synthetic_workbook.py"}
                self.assertEqual(set(z.namelist()),expected)
                for member in z.namelist():
                    p=PurePosixPath(member)
                    self.assertFalse(p.is_absolute() or ".." in p.parts)
                    target=root.joinpath(*p.parts)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(z.read(member))
            env=os.environ.copy()
            env["PYTHONPATH"]=str(root/"src")
            env["PYTHONDONTWRITEBYTECODE"]="1"
            version=subprocess.run([sys.executable,"-c","import sheetshield; print(sheetshield.__version__)"],cwd=root,env=env,capture_output=True,text=True,check=True)
            self.assertEqual(version.stdout.strip(),"0.2.0rc1")
            result=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=root,env=env,capture_output=True,text=True,timeout=180)
            print(result.stdout,result.stderr)
            self.assertEqual(result.returncode,0)
            self.assertIn("Ran 16 tests",result.stderr)

if __name__=="__main__":unittest.main()
