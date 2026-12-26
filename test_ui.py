"""Local Qt smoke test. Model and GeoTIFF I/O are mocked, not claimed verified."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from time import monotonic,sleep
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PIL import Image
try:
    from PySide6.QtCore import QSettings, QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QWheelEvent, QNativeGestureEvent, QPointingDevice, QMouseEvent
except ImportError:
    raise unittest.SkipTest("PySide6 unavailable")
from PySide6.QtWidgets import QApplication,QFileDialog
from PySide6.QtWidgets import QMessageBox
from treecount_engine import Candidate,TREE,UNCERTAIN,BUILDING
from treecount_ai import Result
from treecount_v09 import Window

class GuiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app=QApplication.instance() or QApplication([])
    def test_pointer_drag_click_and_area(self):
        with tempfile.TemporaryDirectory() as d:
            QSettings.setDefaultFormat(QSettings.IniFormat)
            QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,d)
            QSettings.setPath(QSettings.IniFormat,QSettings.SystemScope,d)
            img=Path(d)/'pan.png';Image.new('RGB',(1800,1200),'green').save(img)
            w=Window();w.show();self.app.processEvents()
            self.assertTrue(w.load_image(str(img)));self.app.processEvents()
            v=w.view;vp=v.viewport()
            # Drain deferred viewport/scrollbar layout before recording a drag
            # baseline. Scrollbar style widths differ on macOS, Windows and Linux.
            v.setFocus()
            for _ in range(5):
                v.zoom_in();self.app.processEvents()
            self.app.processEvents()
            center=vp.rect().center()
            def mouse(typ,pos,button,held):
                e=QMouseEvent(typ,QPointF(pos),QPointF(vp.mapToGlobal(pos)),button,held,Qt.NoModifier)
                self.app.sendEvent(vp,e);self.app.processEvents()
            def press(pos=center,button=Qt.LeftButton):mouse(QEvent.MouseButtonPress,pos,button,button)
            def move(pos,held=Qt.LeftButton):mouse(QEvent.MouseMove,pos,Qt.NoButton,held)
            def release(pos=center,button=Qt.LeftButton):mouse(QEvent.MouseButtonRelease,pos,button,Qt.NoButton)
            start=(v.horizontalScrollBar().value(),v.verticalScrollBar().value())
            end=center+QPoint(100,80)
            press();self.assertEqual(w.points,[]);move(end);release(end)
            self.assertEqual(w.points,[]);self.assertEqual(w.manual,0)
            self.assertEqual((v.horizontalScrollBar().value(),v.verticalScrollBar().value()),(start[0]-100,start[1]-80))
            # Drag back to start, then release: still no edit.
            press();move(end);move(center);release();self.assertEqual(w.points,[])
            press();self.assertEqual(w.points,[]);release();self.assertEqual(len(w.points),1);self.assertEqual(w.manual,1)
            # Showing tree info must not shift the selected cross away from
            # the pointer, even when the selection label changes the layout.
            p=w.points[0]
            self.assertLessEqual((v.mapFromScene(QPointF(p.x,p.y))-center).manhattanLength(),2)
            press(button=Qt.RightButton);release(button=Qt.RightButton);self.assertEqual(w.points,[]);self.assertEqual(w.manual,2)
            w.toggle_area()
            press();move(end);release(end);self.assertEqual(w.drawing,[]);self.assertEqual(w.manual,2)
            press();release();self.assertEqual(len(w.drawing),1)
            press(button=Qt.RightButton);release(button=Qt.RightButton);self.assertEqual(w.drawing,[])
            w.cancel_area()
            # A missed movement event or lost grab must not generate a manual cross.
            press();release(end);self.assertEqual(w.points,[])
            press();v.cancel_pointer();release();self.assertEqual(w.points,[])
            w.close()
    def test_zoom_inputs_and_buttons(self):
        with tempfile.TemporaryDirectory() as d:
            QSettings.setDefaultFormat(QSettings.IniFormat)
            QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,d)
            QSettings.setPath(QSettings.IniFormat,QSettings.SystemScope,d)
            img=Path(d)/'zoom.png';Image.new('RGB',(1800,1200),'green').save(img)
            w=Window();w.show();self.app.processEvents()
            self.assertTrue(w.load_image(str(img)));self.app.processEvents()
            v=w.view;vp=v.viewport();w.reverse_zoom.setChecked(False)
            def scale():return v.transform().m11()
            def wheel(pixel,angle,phase=Qt.ScrollPhase.ScrollUpdate,pos=None):
                pos=pos or vp.rect().center()
                event=QWheelEvent(QPointF(pos),QPointF(vp.mapToGlobal(pos)),QPoint(*pixel),QPoint(*angle),
                    Qt.NoButton,Qt.NoModifier,phase,False)
                self.app.sendEvent(vp,event);self.app.processEvents()
            s=scale()
            for pix,angle,phase in [((0,0),(0,0),Qt.ScrollPhase.ScrollBegin),((0,0),(0,0),Qt.ScrollPhase.ScrollEnd),((10,0),(0,0),Qt.ScrollPhase.ScrollUpdate),((0,0),(120,0),Qt.ScrollPhase.NoScrollPhase)]:
                wheel(pix,angle,phase);self.assertAlmostEqual(scale(),s)
            wheel((0,8),(0,0));self.assertGreater(scale(),s)
            s=scale();wheel((0,0),(0,120),Qt.ScrollPhase.NoScrollPhase);self.assertGreater(scale(),s)
            s=scale();wheel((0,-6),(0,0),Qt.ScrollPhase.ScrollMomentum);self.assertAlmostEqual(scale(),s)
            w.reverse_zoom.setChecked(True);s=scale();wheel((0,8),(0,0));self.assertLess(scale(),s)
            w.reverse_zoom.setChecked(False);s=scale();w.zoom_in_btn.click();self.assertGreater(scale(),s)
            s=scale();w.zoom_out_btn.click();self.assertLess(scale(),s)
            # Zoom keeps the scene coordinate beneath a noncentral pointer when both axes scroll.
            for _ in range(5):
                v.zoom_in();self.app.processEvents()
            self.app.processEvents()
            self.assertGreater(v.horizontalScrollBar().maximum(),v.horizontalScrollBar().minimum())
            self.assertGreater(v.verticalScrollBar().maximum(),v.verticalScrollBar().minimum())
            pos=QPoint(vp.width()//3,vp.height()//3);before=v.mapToScene(pos)
            wheel((0,0),(0,120),Qt.ScrollPhase.NoScrollPhase,pos)
            # Anchor error is measured in logical viewport pixels, not source
            # pixels (which change meaning with the magnification).
            self.assertLessEqual((v.mapFromScene(before)-pos).manhattanLength(),2)
            # Native pinch, if delivered by Qt, changes magnification in the proper direction.
            pos=vp.rect().center();s=scale()
            e=QNativeGestureEvent(Qt.NativeGestureType.ZoomNativeGesture,QPointingDevice.primaryPointingDevice(),2,QPointF(pos),QPointF(pos),QPointF(vp.mapToGlobal(pos)),.15,QPointF(0,0))
            self.app.sendEvent(vp,e);self.assertGreater(scale(),s)
            for _ in range(120):v.zoom_out()
            self.assertGreaterEqual(scale(),v.fit_scale()*.94)
            w.fit();self.assertAlmostEqual(scale(),v.fit_scale(),delta=v.fit_scale()*.04)
            self.assertEqual(len(w.points),0);w.close()
    def test_project_and_automatic_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            QSettings.setDefaultFormat(QSettings.IniFormat)
            QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,d)
            QSettings.setPath(QSettings.IniFormat,QSettings.SystemScope,d)
            root=Path(d)/'all'; (root/'odm_orthophoto').mkdir(parents=True)
            Image.new('RGB',(800,600),(30,100,30)).save(root/'odm_orthophoto/odm_orthophoto.tif')
            (root/'chm.tif').touch();w=Window();w.show();self.app.processEvents()
            with patch.object(QFileDialog,'getExistingDirectory',return_value=d):w.open_project()
            self.assertEqual(Path(w.chm),root/'chm.tif');self.assertFalse(w.advanced.isVisible());w.profile.setCurrentIndex(w.profile.findData('mature'));self.assertEqual(w.params[0].value(),10.)
            result=Result([Candidate(50,50,TREE,area_m2=12,height_m=5)],{})
            def fake(path,chm,settings,cache,progress):
                self.assertEqual(settings['params'][0],10.);settings['params']=[10.,1.75,.25,25.];return result
            with patch('treecount_v09.adaptive_crown_analysis',side_effect=fake):
                w.analyze();end=monotonic()+5
                while w.busy and monotonic()<end:self.app.processEvents();sleep(.01)
            self.assertFalse(w.busy);self.assertEqual(w.params[1].value(),1.75);self.assertTrue(w.last_settings['auto']);self.assertIn('Medelhöjd',w.details.text())
            w.edit(50,50,False);self.assertIn('5.0 m',w.selection.text());self.assertEqual(w.manual,0)
            w.toggle_area()
            for xy in [(0,0),(100,0),(100,100),(0,100)]:w.edit(*xy,False)
            w.toggle_area();self.assertEqual(len(w.area),4);self.assertEqual(len(w.inventory_points()),1)
            w.project_name='Inventering A';w.survey_date='2026-12-17'
            project=Path(d)/'saved.treecount'
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(project),'')):w.save_session_dialog()
            self.assertTrue(project.exists());w2=Window();w2.show();self.app.processEvents()
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(project),'')):w2.open_session()
            self.assertEqual(w2.points,w.points);self.assertEqual(w2.area,w.area);self.assertEqual(w2.project_name,'Inventering A');self.assertEqual(w2.survey_date,'2026-12-17');w2.clear_area();self.assertFalse(w2.area);self.assertEqual(w2.profile.currentData(),'mature');self.assertEqual(w2.params[0].value(),10.);w2.close()
            w.advanced_button.click();self.assertTrue(w.advanced.isVisible());w.close();self.app.processEvents()
    def test_multiscale_and_project_reset(self):
        with tempfile.TemporaryDirectory() as d:
            img=Path(d)/'test.png';Image.new('RGB',(800,600),'green').save(img)
            w=Window();w.show();self.app.processEvents()
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(img),'')):w.open()
            self.assertEqual(w.mode.currentData(),'MULTI')
            self.assertFalse(w.profile.isEnabled());self.assertFalse(w.target.isEnabled());self.assertTrue(w.threshold.isEnabled())
            self.assertIn('CHM:',w.inputs.text())
            with patch('treecount_v09.multiscale_analysis',return_value=Result([Candidate(50,50,UNCERTAIN)],{'multi_passes':1,'multi_scales':[None],'multi_duplicates':0,'multi_bridges':0})):
                w.analyze();end=monotonic()+5
                while w.busy and monotonic()<end:self.app.processEvents();sleep(.01)
            self.assertFalse(w.busy);self.assertEqual(w.last_settings['mode'],'MULTI');self.assertEqual(len(w.points),1)
            w.area=((0,0),(100,0),(100,100),(0,100));w.cache['test']=1
            with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):w.reset_analysis()
            self.assertEqual(w.path,str(img));self.assertTrue(w.area);self.assertFalse(w.points);self.assertFalse(w.cache);self.assertIsNone(w.last_settings)
            with patch.object(QMessageBox,'question',return_value=QMessageBox.No):w.new_project()
            self.assertEqual(w.path,str(img))
            with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):w.new_project()
            self.assertIsNone(w.img);self.assertFalse(w.area);self.assertFalse(w.scene.items())
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(img),'')):w.open()
            self.assertEqual(w.path,str(img));self.assertEqual(w.mode.currentData(),'MULTI');w.close()
    def test_flag_and_gui_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            QSettings.setDefaultFormat(QSettings.IniFormat)
            QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,d)
            QSettings.setPath(QSettings.IniFormat,QSettings.SystemScope,d)
            w=Window();w.show();self.app.processEvents()
            self.assertEqual(w.lang,'sv');self.assertEqual(w.mode.currentData(),'CROWN');self.assertFalse(w.advanced.isVisible());self.assertTrue(w.auto.isChecked());w.advanced_button.click();self.assertTrue(w.advanced.isVisible());w.auto.setChecked(False)
            img=Path(d)/'trees.png'; Image.new('RGB',(800,600),(30,100,30)).save(img)
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(img),'')):w.open()
            w.chm=str(Path(d)/'chm.tif');w.mode.setCurrentIndex(w.mode.findData('CROWN'))
            result=Result([Candidate(50,50,TREE,None,None,'crown',(((10,10),(90,10),(90,90),(10,90),(10,10)),),15.0,5.0),Candidate(200,100,UNCERTAIN),Candidate(400,200,BUILDING)],{'crown_seeds':4,'crown_merged':1,'crown_removed_small':0,'crown_segments':3,'crown_ai_supported':0})
            self.assertFalse(w.threshold.isEnabled());w.use_ai.setChecked(True);self.assertTrue(w.threshold.isEnabled());w.use_ai.setChecked(False)
            with patch('treecount_v09.crown_analysis',return_value=result):
                w.analyze();end=monotonic()+5
                while w.busy and monotonic()<end:self.app.processEvents();sleep(.01)
            self.assertFalse(w.busy);self.assertEqual(len(w.points),3)
            self.assertIn('Sannolika träd: 1',w.status.text());w.flag.click();self.app.processEvents()
            self.assertEqual(w.lang,'en');self.assertEqual(w.image_open.text(),'Open image…');self.assertIn('Likely trees: 1',w.status.text());self.assertEqual(w.mode.currentData(),'CROWN');self.assertEqual(len(w.points),3)
            w.show_crowns.setChecked(False);w.show_crowns.setChecked(True);w.show_buildings.setChecked(True);w.edit(400,200,False);self.assertEqual(w.points[2].kind,TREE)
            pdf=Path(d)/'test.pdf';png=Path(d)/'test.png'
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(pdf),'')):w.pdf()
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(png),'')):w.export()
            self.assertEqual(pdf.read_bytes()[:4],b'%PDF')
            with Image.open(png) as opened:self.assertEqual(opened.size,(800,600))
            w.flag.click();self.assertEqual(w.lang,'sv');self.assertEqual(w.manual,1);w.close();self.app.processEvents()

    def test_grouped_menus_and_action_state(self):
        with tempfile.TemporaryDirectory() as d:
            img=Path(d)/'trees.png'; Image.new('RGB',(800,600),'green').save(img)
            w=Window();self.addCleanup(w.close)
            w.show();self.app.processEvents()
            self.assertEqual(w.session_button.menu(),w.session_menu)
            self.assertIn(w.webodm_open,w.session_menu.actions())
            self.assertIn(w.image_open,w.session_menu.actions())
            self.assertIn(w.chm_open,w.session_menu.actions())
            self.assertIn(w.session_open,w.session_menu.actions())
            self.assertIn(w.rgb_action,w.analysis_menu.actions())
            self.assertIn(w.dense_action,w.analysis_menu.actions())
            self.assertIn(w.analyze_action,w.analysis_menu.actions())
            self.assertIn(w.pdf_action,w.export_menu.actions())
            self.assertIn(w.image_export,w.export_menu.actions())
            self.assertIn(w.session_csv,w.export_menu.actions())
            self.assertIn(w.session_geojson,w.export_menu.actions())
            self.assertIn(w.show_uncertain,w.view_menu.actions())
            self.assertFalse(w.analysis_button.isEnabled())
            self.assertFalse(w.export_button.isEnabled())
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(img),'')):
                w.image_open.trigger()
            self.assertIsNotNone(w.img)
            self.assertTrue(w.analysis_button.isEnabled())
            self.assertFalse(w.export_button.isEnabled())
            self.assertTrue(w.chm_open.isEnabled())
            with patch.object(w,'analyze') as run:
                w.rgb_action.trigger();run.assert_called_once()
            self.assertEqual(w.mode.currentData(),'RGB')
            w.area=((0,0),(300,0),(300,300),(0,300))
            w.last_settings={'mode':'RGB','analysis_area':w.area}
            w.points=[Candidate(50,50,TREE),Candidate(100,50,UNCERTAIN)]
            w.update_controls()
            self.assertTrue(w.export_button.isEnabled())
            w.show_uncertain.setChecked(True);self.assertEqual(len(w.shown()),2)
            w.show_uncertain.trigger();self.assertEqual(len(w.shown()),1)
            w.toggle_area()
            self.assertFalse(w.session_button.isEnabled())
            self.assertFalse(w.analysis_button.isEnabled())
            self.assertFalse(w.export_button.isEnabled())
            w.cancel_area()
            self.assertTrue(w.export_button.isEnabled())
            w.lang='en';w.translate()
            self.assertEqual(w.session_button.text(),'Project')
            self.assertEqual(w.analysis_button.text(),'Analysis')
            self.assertEqual(w.view_button.text(),'View')
            self.assertEqual(w.rgb_action.text(),'Crown analysis (RGB)')
            self.assertEqual(w.advanced_button.text(),'Settings')

    def test_inventory_export_respects_scope_not_visibility(self):
        import csv
        with tempfile.TemporaryDirectory() as d:
            img=Path(d)/'trees.png'; Image.new('RGB',(800,600),'green').save(img)
            w=Window(); self.addCleanup(w.close)
            self.assertTrue(w.load_image(str(img)))
            self.assertFalse(w.session_csv.isEnabled())
            w.area=((0,0),(300,0),(300,300),(0,300))
            w.show_uncertain.setChecked(False);w.show_buildings.setChecked(False)
            w.last_settings={'mode':'RGB','analysis_area':w.area}
            w.points=[Candidate(50,50,TREE),Candidate(100,50,UNCERTAIN),Candidate(120,50,BUILDING),Candidate(400,50,TREE)]
            w.update_controls()
            self.assertTrue(w.session_csv.isEnabled())
            target=Path(d)/'inventory.csv'
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(target),'')):
                w.session_csv.trigger()
            with target.open(encoding='utf-8-sig',newline='') as f:
                self.assertEqual([r['classification'] for r in csv.DictReader(f)], [TREE,UNCERTAIN,BUILDING])
            w.area=((0,0),(200,0),(200,200),(0,200));w.update_controls()
            self.assertFalse(w.session_csv.isEnabled())
            self.assertFalse(w.session_geojson.isEnabled())
            with patch.object(QFileDialog,'getSaveFileName') as dialog:
                w.export_inventory('csv')
                dialog.assert_not_called()

    def test_learning_actions_and_boundary(self):
        from treecount_rgb import REVIEW_POLICY
        from treecount_learning import LEARNED_POLICY
        from treecount_validation import save_reference
        with tempfile.TemporaryDirectory() as d:
            img=Path(d)/'trees.png'; Image.new('RGB',(800,600),'green').save(img)
            w=Window();self.addCleanup(w.close)
            self.assertTrue(w.load_image(str(img)))
            from treecount_land import POLICY as CONTEXT_POLICY
            self.assertEqual(w.rgb_policy.currentData(),CONTEXT_POLICY if w.terrain_model else REVIEW_POLICY)
            self.assertGreaterEqual(w.rgb_policy.findData(CONTEXT_POLICY),0)
            self.assertTrue(w.land_load.isEnabled())
            self.assertFalse(w.land_sample.isEnabled())
            self.assertGreaterEqual(w.rgb_policy.findData(LEARNED_POLICY),0)
            self.assertTrue(w.learn_fit.isEnabled())
            self.assertTrue(w.learn_reference.isEnabled())
            self.assertFalse(w.learn_reviewed.isEnabled())
            area=((10,10),(250,10),(250,250),(10,250))
            r=Path(d)/'ref.tcref';save_reference(r,img,(800,600),area,[Candidate(50,50,TREE,source='manual')])
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(r),'')):
                w.open_reference_area()
            self.assertEqual(w.area,area)
            self.assertEqual(w.points,[])
            w.last_settings={'mode':'RGB','analysis_area':area}
            w.points=[Candidate(50,50,UNCERTAIN)];w.update_controls()
            self.assertFalse(w.learn_reviewed.isEnabled())
            w.points=[Candidate(50,50,TREE)];w.update_controls()
            self.assertTrue(w.learn_reviewed.isEnabled())

if __name__=='__main__':unittest.main()
