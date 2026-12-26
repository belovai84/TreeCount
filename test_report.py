import tempfile
import unittest
import shutil
import subprocess
from pathlib import Path
from PIL import Image
from treecount_engine import Candidate,TREE,UNCERTAIN
from treecount_area import Metrics
from treecount_report import histogram,write_report

class Report(unittest.TestCase):
    def test_height_bins(self):
        bins=histogram([10,14.9,15,20,38.6]);self.assertEqual(sum(n for a,b,n in bins),5);self.assertEqual(bins[0],(10,15,2));self.assertEqual(bins[-1],(35,40,1))
        self.assertEqual(histogram([]),[])
    def test_pdf_bilingual(self):
        with tempfile.TemporaryDirectory() as d:
            for lang,expected in [('sv','Höjdfördelning'),('en','Height distribution')]:
                path=Path(d)/(lang+'.pdf')
                write_report(path,Image.new('RGB',(800,600),'#52745c'),[Candidate(10,10,TREE,height_m=19.6,area_m2=10),Candidate(20,20,UNCERTAIN)],Metrics(10000,100,1,30),True,'Test & inventering','2026-12-17','orthophoto.tif','Crown segmentation',0,lang)
                self.assertEqual(path.read_bytes()[:4],b'%PDF')
                if shutil.which('pdftotext'):
                    txt=subprocess.check_output(['pdftotext','-enc','UTF-8',str(path),'-']).decode()
                    self.assertIn(expected,txt);self.assertIn('30.0 %',txt);self.assertIn('Test & inventering',txt)
                    self.assertEqual(txt.count('\f'),2)
    def test_review_only_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'review.pdf'
            write_report(p,Image.new('RGB',(800,600),'green'),[Candidate(10,10,UNCERTAIN)],Metrics(10000,100,reason='review_only'),True,'Review','2026-12-17','x.png','AI multi-scale',0,'en')
            self.assertEqual(p.read_bytes()[:4],b'%PDF')
            if shutil.which('pdftotext'):
                txt=subprocess.check_output(['pdftotext','-enc','UTF-8',str(p),'-']).decode()
                self.assertIn('all candidates need review',txt.replace('\n',' '))
    def test_rgb_core_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'cores.pdf'
            write_report(p,Image.new('RGB',(800,600),'green'),[Candidate(10,10,TREE)],Metrics(10000,100,1),True,'Core test','2026-12-17','x.tif','RGB crown cores',0,'en',focused=True,rgb_cores=True)
            self.assertEqual(p.read_bytes()[:4],b'%PDF')
            if shutil.which('pdftotext'):
                txt=subprocess.check_output(['pdftotext','-enc','UTF-8',str(p),'-']).decode().replace('\n',' ')
                self.assertIn('partial crown cores',txt)
                self.assertIn('0 (0.0 %)',txt)
                self.assertIn('not calculated from these cores',txt)
                self.assertNotIn('union of red crown outlines',txt)
    def test_missing_data(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'empty.pdf';write_report(path,Image.new('RGB',(20,20),'green'),[],Metrics(reason='no_area'),False,'Empty','2026-12-17','x.png','AI',0,'en')
            self.assertEqual(path.read_bytes()[:4],b'%PDF')

if __name__=='__main__':unittest.main()
