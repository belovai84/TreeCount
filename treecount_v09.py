"""TreeCount v0.10.2 — bilingual, local drone tree inventory."""
import math
import sys
from statistics import median
from pathlib import Path
from datetime import date
from treecount_area import polygon, inside, measure, Metrics
from treecount_report import write_report
from treecount_export import write_inventory
from treecount_zoom import ZOOM_STEP, wheel_factor, bounded_zoom, pinch_factor
from treecount_pointer import PointerGesture
from time import perf_counter
from PIL import Image, ImageOps, ImageDraw
from PySide6.QtCore import Qt, QThread, Signal, Slot, QSettings, QSize, QLocale, QTimer, QEvent
from PySide6.QtGui import QPixmap,QImage,QPen,QColor,QPainter,QIcon,QPainterPath
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
    QPushButton,QLabel,QFileDialog,QGraphicsView,QGraphicsScene,QMessageBox,QComboBox,
    QDoubleSpinBox,QCheckBox,QSpinBox,QProgressBar,QMenu,QDialog,QDialogButtonBox,QFormLayout,QLineEdit,QDateEdit,QInputDialog)
from PySide6.QtCore import QDate
from treecount_engine import (Candidate,TREE,UNCERTAIN,BUILDING,COLORS,height_analysis,
    counts,visible,nearest,confirm)
from treecount_ai import Result, ai_hybrid_analysis, ai_only_analysis
from treecount_multiscale import multiscale_analysis,native_resolution
from treecount_dense import dense_analysis, scope_matches, DEFAULT_CROWN_WIDTH_M
from treecount_rgb import rgb_analysis, DEFAULT_SPACING, LEGACY_POLICY, RECOVERY_POLICY, SEGMENT_POLICY, REVIEW_POLICY, GAP_POLICY
from treecount_crowns import crown_analysis, adaptive_crown_analysis
from treecount_project import discover, generate_chm, chm_metadata
from treecount_session import save_session,load_session
from treecount_validation import save_reference,load_reference,evaluate_inventory,TOLERANCE_M
from treecount_review_view import preview as review_preview
from treecount_learning import (LEARNED_POLICY, learned_analysis, packet_from_plot, save_packet, load_packet, fit as fit_learning, save_model, load_model, training_image)

from treecount_land import (POLICY as CONTEXT_POLICY, contextual_analysis, default_model_path,
    CLASSES as LAND_CLASSES, load_model as load_land_model, save_model as save_land_model,
    fit as fit_land, packet_from_plot as land_packet, save_packet as save_land_packet, load_packet as load_land_packet)

PROFILES={'young':(2.,'Ungskog','Young trees'),'mixed':(5.,'Blandad vegetation','Mixed vegetation'),'mature':(10.,'Mogen skog','Mature trees')}

PHASES={
    'land_features':('Analyserar marktyper lokalt…','Analysing terrain locally…'),
    'land_filter':('Kontrollerar trädkandidater mot marktypen…','Checking crown candidates against terrain…'),
    'learn_features':('Beräknar lokala kronfunktioner…','Computing local crown features…'),
    'learn_train':('Tränar lokal modell…','Training local model…'),
    'rgb_gaps':('Söker lokala luckor mellan trädkronor…','Searching local gaps between crowns…'),
    'rgb_gap_review':('Kontrollerar nya kronförslag i originalbilden…','Checking new crown proposals in the original image…'),
    'rgb_review':('Granskar osäkra trädkronor i detalj…','Reviewing uncertain crowns at higher resolution…'),
    'rgb_segments':('Avgränsar synliga kronkärnor och granskar överlapp…','Separating visible crown cores and checking overlap…'),
    'rgb_scales':('Söker synliga kronor i flera storlekar…','Searching visible crowns at multiple sizes…'),
    'rgb_recover':('Kompletterar mörka och täta kronor lokalt…','Checking dark and crowded crowns locally…'),
    'rgb_merge':('Kontrollerar närliggande kroncentra…','Checking nearby crown centres…'),
    'dense_gaps':('Söker efter missade kronor i mindre, förskjutna AI-rutor…','Searching for missed crowns in smaller, shifted AI windows…'),
    'multi_1':('AI: fin skala (1)…','AI: fine scale (1)…'),
    'multi_2':('AI: mellanskala (2)…','AI: medium scale (2)…'),
    'multi_3':('AI: grov skala (3)…','AI: coarse scale (3)…'),
    'multi_merge':('Sammanför AI-resultat och kontrollerar dubbelräkningar…','Merging AI detections and checking duplicates…'),
    'multi_appearance':('Granskar färg, textur och kronform…','Checking colour, texture and crown shape…'),
    'terrain':('Uppskattar marknivån från punktmolnet…','Estimating ground from point cloud…'),
    'auto':('Anpassar inställningar efter kronornas storlek…','Adapting settings to estimated crown scale…'),
    'chm':('Skapar höjdmodell lokalt…','Creating height model locally…'),
    'height':('Läser ortofoto och höjdmodell…','Reading orthophoto and height model…'),
    'prepare':('Förbereder AI-bild i vald skala…','Preparing image at selected AI scale…'),
    'model':('Läser in AI-modellen (kan hämtas första gången)…','Loading AI model (initial download may be needed)…'),
    'inference':('DeepForest identifierar trädkronor…','DeepForest is detecting tree crowns…'),
    'cached':('Återanvänder sparade AI-rutor…','Reusing cached AI detections…'),
    'seeds':('Hittar lokala kroncentra…','Finding local crown centres…'),
    'watershed':('Segmenterar och sammanfogar kronor…','Segmenting and merging crowns…'),
    'classify':('Bedömer kronform, färg och höjd…','Evaluating crown shape, colour and height…'),
    'fusion':('Kombinerar AI-rutor och höjdtoppar…','Combining AI boxes and height peaks…'),
    'legacy':('Analyserar höjdmodellen…','Analysing height model…'),
    'start':('Startar lokal analys…','Starting local analysis…'),
}

class Worker(QThread):
    done=Signal(object); error=Signal(str); phase=Signal(str)
    def __init__(self,img,path,chm,settings,cache):
        super().__init__(); self.img=img; self.path=path; self.chm=chm
        self.settings=settings; self.cache=cache
    def run(self):
        try:
            s=self.settings; mode=s['mode']; args=(s['target'],s['patch'],s['threshold'])
            if mode=='RGB':
                result=(contextual_analysis if s.get('rgb_policy')==CONTEXT_POLICY else learned_analysis if s.get('rgb_policy')==LEARNED_POLICY else rgb_analysis)(self.img,self.path,s,self.phase.emit)
            elif mode=='DENSE':
                result=dense_analysis(self.img,self.path,s,self.cache,self.phase.emit)
            elif mode=='MULTI':
                result=multiscale_analysis(self.img,self.path,self.chm,s,self.cache,self.phase.emit)
            elif mode=='CROWN' and s.get('auto'):
                result=adaptive_crown_analysis(self.path,self.chm,s,self.cache,self.phase.emit)
            elif mode=='CROWN':
                result=crown_analysis(self.path,self.chm,s['params'],s['prominence'],s['min_area'],s['max_area'],
                    s['filter'],s['strength'],s['use_ai'],*args,self.cache,self.phase.emit)
            elif mode=='AI3D':
                result=ai_hybrid_analysis(self.path,self.chm,s['params'],*args,
                    s['filter'],s['strength'],self.cache,self.phase.emit)
            elif mode=='AI':
                result=ai_only_analysis(self.img,self.path,*args,self.cache,self.phase.emit)
            else:
                self.phase.emit('legacy')
                result=Result(height_analysis(self.path,self.chm,s['params'],mode,s['filter'],s['strength']),{})
            self.done.emit(result)
        except Exception as e: self.error.emit(f'{type(e).__name__}: {e}')

class LearningWorker(QThread):
    done=Signal(object);error=Signal(str);phase=Signal(str)
    def __init__(self,job):
        super().__init__();self.job=job
    def run(self):
        try:self.done.emit(self.job(self.phase.emit))
        except Exception as e:self.error.emit(f'{type(e).__name__}: {e}')

class CHMWorker(QThread):
    done=Signal(object);error=Signal(str);phase=Signal(str)
    def __init__(self,project,target):
        super().__init__();self.project=project;self.target=target
    def run(self):
        try:self.done.emit(generate_chm(self.project,self.target,self.phase.emit))
        except Exception as e:self.error.emit(str(e))

class View(QGraphicsView):
    def __init__(self,scene):
        super().__init__(scene)
        self.reverse_wheel=False
        self._pointer=None
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        # Selection/status labels may resize the viewport after an edit.
        # Keep the visible map origin stable rather than recentering underneath
        # the user's pointer. The fit command still explicitly centres the map.
        self.setResizeAnchor(QGraphicsView.NoAnchor)
        self.setRenderHint(QPainter.SmoothPixmapTransform,True)
    def fit_scale(self):
        r=self.sceneRect();v=self.viewport()
        if r.width()<=0 or r.height()<=0:return None
        return min(max(1,v.width()-4)/r.width(),max(1,v.height()-4)/r.height())
    def fit_map(self):
        self.cancel_pointer()
        if not self.scene() or not self.scene().items():return
        self.resetTransform()
        self.fitInView(self.sceneRect(),Qt.KeepAspectRatio)
    def zoom(self,factor,pos=None):
        if not self.scene() or not self.scene().items():return
        current=self.transform().m11();fit=self.fit_scale()
        if fit is None:return
        target=bounded_zoom(current,factor,fit)
        if abs(target-current)<=current*1e-10:return
        pos=pos if pos is not None else self.viewport().rect().center()
        # Anchor at the actual event position, not at a stale global cursor.
        before=self.mapToScene(pos)
        self.scale(target/current,target/current)
        after=self.mapFromScene(before)
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()+after.x()-pos.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value()+after.y()-pos.y())
    def zoom_in(self):self.zoom(ZOOM_STEP)
    def zoom_out(self):self.zoom(1/ZOOM_STEP)
    def wheelEvent(self,e):
        px=e.pixelDelta();an=e.angleDelta()
        factor=wheel_factor((px.x(),px.y()),(an.x(),an.y()),self.reverse_wheel,e.phase()==Qt.ScrollPhase.ScrollMomentum)
        if factor!=1.:self.cancel_pointer()
        self.zoom(factor,e.position().toPoint());e.accept()
    def viewportEvent(self,e):
        if e.type()==QEvent.Type.UngrabMouse:self.cancel_pointer()
        if e.type()==QEvent.Type.NativeGesture and e.gestureType()==Qt.NativeGestureType.ZoomNativeGesture:
            factor=pinch_factor(e.value())
            if factor!=1.:self.cancel_pointer()
            self.zoom(factor,e.position().toPoint());e.accept();return True
        return super().viewportEvent(e)
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape and self._pointer is not None:
            self.cancel_pointer();e.accept();return
        if e.key()==Qt.Key_Escape and self.window().drawing is not None:
            self.window().cancel_area();e.accept();return
        if e.key() in (Qt.Key_Plus,Qt.Key_Equal,Qt.Key_Minus,Qt.Key_0):
            if e.key()==Qt.Key_0:self.fit_map()
            elif e.key()==Qt.Key_Minus:self.zoom_out()
            else:self.zoom_in()
            e.accept();return
        super().keyPressEvent(e)
    BUTTONS={Qt.LeftButton:'left', Qt.MiddleButton:'middle', Qt.RightButton:'right'}
    def cancel_pointer(self):
        if getattr(self,'_pointer',None) is not None:
            self._pointer=None
            self.viewport().unsetCursor()
    def _pan(self,delta):
        dx,dy=delta
        if dx:self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-dx)
        if dy:self.verticalScrollBar().setValue(self.verticalScrollBar().value()-dy)
    @staticmethod
    def _pos(e):
        p=e.position().toPoint()
        return p.x(),p.y()
    def mousePressEvent(self,e):
        button=self.BUTTONS.get(e.button())
        if button is None:
            super().mousePressEvent(e);return
        self.cancel_pointer()
        if self.scene() and self.scene().items():
            self.setFocus()
            self._pointer=PointerGesture(button,self._pos(e),QApplication.startDragDistance())
        # No tree or polygon edits on press. Wait for release so movement can be classified.
        e.accept()
    def mouseMoveEvent(self,e):
        gesture=self._pointer
        if gesture is None:
            super().mouseMoveEvent(e);return
        pressed=next((key for key,name in self.BUTTONS.items() if name==gesture.button),Qt.NoButton)
        if not e.buttons() & pressed:
            self.cancel_pointer();e.accept();return
        self._pan(gesture.move(self._pos(e)))
        if gesture.dragged and gesture.button in ('left','middle'):
            self.viewport().setCursor(Qt.ClosedHandCursor)
        e.accept()
    def mouseReleaseEvent(self,e):
        gesture=self._pointer
        if gesture is None:
            if e.button() in self.BUTTONS:e.accept()
            else:super().mouseReleaseEvent(e)
            return
        if self.BUTTONS.get(e.button())!=gesture.button:
            self.cancel_pointer();e.accept();return
        delta,click=gesture.finish(self._pos(e))
        self._pan(delta)
        self.cancel_pointer()
        if click:
            p=self.mapToScene(e.position().toPoint())
            self.window().edit(p.x(),p.y(),click=='right')
        e.accept()
    def mouseDoubleClickEvent(self,e):
        # A double click is handled like an ordinary second press, not a scene action.
        self.mousePressEvent(e)
    def focusOutEvent(self,e):
        self.cancel_pointer()
        super().focusOutEvent(e)


def flag_icon(lang):
    pix=QPixmap(60,40); pix.fill(QColor('#006aa7' if lang=='sv' else '#012169'))
    p=QPainter(pix); p.setRenderHint(QPainter.Antialiasing)
    if lang=='sv':
        p.fillRect(18,0,8,40,QColor('#fecc00')); p.fillRect(0,16,60,8,QColor('#fecc00'))
    else:
        for c,width in [('#ffffff',9),('#c8102e',4)]:
            p.setPen(QPen(QColor(c),width)); p.drawLine(0,0,60,40); p.drawLine(0,40,60,0)
        p.fillRect(23,0,14,40,QColor('white')); p.fillRect(0,13,60,14,QColor('white'))
        p.fillRect(26,0,8,40,QColor('#c8102e')); p.fillRect(0,16,60,8,QColor('#c8102e'))
    p.end(); return QIcon(pix)

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.prefs=QSettings('TreeCount','TreeCount'); self.lang=self.prefs.value('language','sv')
        if self.lang not in ('sv','en'): self.lang='sv'
        self.setWindowIcon(tree_icon()); self.resize(1250,830)
        self.img=self.path=self.chm=self.worker=None
        self.points=[];self.selected=None; self.manual=0; self.last_settings=None; self.last_stats={}; self.last_seconds=None
        self.project=None;self.chm_source=None;self.generated=False;self.cache={}; self.busy=False; self.phase='start'; self.overlay=[]
        self.area=();self.drawing=None;self.area_cache=None;self.area_key=None;self.revision=0;self.project_name="";self.survey_date=date.today().isoformat()
        self.labels=[]
        self.terrain_model=None;self.context_crown_model=None
        try:
            if default_model_path().is_file():self.terrain_model=load_land_model(default_model_path())
        except (ValueError,OSError):pass
        w=QWidget(); self.setCentralWidget(w); layout=QVBoxLayout(w)
        bar=QHBoxLayout(); layout.addLayout(bar)
        # One entry point per workflow; menu actions call the existing handlers.
        self.session_button,self.session_menu=self.menu_button(bar,'Projekt','Project')
        self.session_new=self.menu_action(self.session_menu,'Nytt projekt / rensa projekt','New project / clear project',self.new_project)
        self.image_open=self.menu_action(self.session_menu,'Öppna bild…','Open image…',self.open)
        self.webodm_open=self.menu_action(self.session_menu,'Öppna WebODM-projekt…','Open WebODM project…',self.open_project)
        self.session_open=self.menu_action(self.session_menu,'Öppna sparat projekt…','Open saved project…',self.open_session)
        self.chm_open=self.menu_action(self.session_menu,'Lägg till CHM…','Add CHM…',self.open_chm)
        self.session_menu.addSeparator()
        self.session_save=self.menu_action(self.session_menu,'Spara projekt…','Save project…',self.save_session_dialog)
        self.session_meta=self.menu_action(self.session_menu,'Projektuppgifter…','Project details…',self.project_details)
        self.session_menu.addSeparator()
        self.session_reset=self.menu_action(self.session_menu,'Rensa analys','Clear analysis',self.reset_analysis)
        self.learning_menu=self.session_menu.addMenu('')
        self.learn_reference=self.learning_menu.addAction('');self.learn_reference.triggered.connect(self.training_reference)
        self.learn_reviewed=self.learning_menu.addAction('');self.learn_reviewed.triggered.connect(self.training_reviewed)
        self.learn_fit=self.learning_menu.addAction('');self.learn_fit.triggered.connect(self.train_local)
        self.learning_menu.addSeparator()
        self.land_sample=self.learning_menu.addAction('');self.land_sample.triggered.connect(self.training_land)
        self.land_fit=self.learning_menu.addAction('');self.land_fit.triggered.connect(self.train_land)
        self.land_load=self.learning_menu.addAction('');self.land_load.triggered.connect(self.choose_land)
        self.context_crown_load=self.learning_menu.addAction('');self.context_crown_load.triggered.connect(self.choose_context_crown)
        self.context_crown_reset=self.learning_menu.addAction('');self.context_crown_reset.triggered.connect(self.reset_context_crown)
        self.reference_menu=self.session_menu.addMenu('')
        self.ref_save=self.reference_menu.addAction('');self.ref_save.triggered.connect(self.save_reference_dialog)
        self.ref_compare=self.reference_menu.addAction('');self.ref_compare.triggered.connect(self.compare_reference)
        self.ref_area=self.reference_menu.addAction('');self.ref_area.triggered.connect(self.open_reference_area)
        self.analysis_button,self.analysis_menu=self.menu_button(bar,'Analys','Analysis')
        self.analyze_action=self.analysis_menu.addAction('');self.analyze_action.triggered.connect(self.analyze)
        self.rgb_action=self.menu_action(self.analysis_menu,'Kronanalys (bild)','Crown analysis (RGB)',self.start_rgb)
        self.dense_action=self.menu_action(self.analysis_menu,'Tät skog (AI)','Dense forest (AI)',self.start_dense)
        self.export_button,self.export_menu=self.menu_button(bar,'Export','Export')
        self.pdf_action=self.menu_action(self.export_menu,'PDF-rapport…','PDF report…',self.pdf)
        self.image_export=self.menu_action(self.export_menu,'Bild…','Image…',self.export)
        self.session_csv=self.menu_action(self.export_menu,'Kandidater (CSV)…','Candidates (CSV)…',lambda: self.export_inventory('csv'))
        self.session_geojson=self.menu_action(self.export_menu,'Kartpunkter (GeoJSON)…','Map points (GeoJSON)…',lambda: self.export_inventory('geojson'))
        self.view_button,self.view_menu=self.menu_button(bar,'Visa','View')
        self.show_crowns=self.check_action(self.view_menu,'Visa kronkonturer','Show crown outlines',True)
        self.show_uncertain=self.check_action(self.view_menu,'Visa gula','Show yellow',True)
        self.show_buildings=self.check_action(self.view_menu,'Visa blå','Show blue',False)
        self.show_boxes=self.check_action(self.view_menu,'Visa AI-rutor','Show AI boxes',False)
        self.view_menu.addSeparator()
        self.reverse_zoom=self.check_action(self.view_menu,'Omvänd scrollzoom','Reverse scroll zoom',self.prefs.value('reverse_wheel',False,type=bool))
        self.advanced_button=QPushButton();self.advanced_button.setCheckable(True);self.advanced_button.toggled.connect(self.toggle_advanced);bar.addWidget(self.register(self.advanced_button,'Inställningar','Settings'))
        bar.addStretch(); self.flag=QPushButton(); self.flag.setIconSize(QSize(30,20)); self.flag.clicked.connect(self.toggle_language); bar.addWidget(self.flag)
        self.inputs=QLabel(); self.inputs.setWordWrap(True); layout.addWidget(self.inputs)
        quick=QHBoxLayout();layout.addLayout(quick)
        quick.addWidget(self.register(QLabel(),'Inventering','Inventory'));self.profile=QComboBox();quick.addWidget(self.profile)
        for key in PROFILES:self.profile.addItem('',key)
        self.auto_note=QLabel();quick.addWidget(self.auto_note);quick.addStretch()
        self.advanced=QWidget();adv=QVBoxLayout(self.advanced);adv.setContentsMargins(0,0,0,0);layout.addWidget(self.advanced)
        self.auto=QCheckBox();self.auto.setChecked(True);adv.addWidget(self.register(self.auto,'Anpassa kroninställningar automatiskt','Adapt crown settings automatically'))
        settings=QHBoxLayout(); adv.addLayout(settings)
        settings.addWidget(self.register(QLabel(),'Metod','Method')); self.mode=QComboBox(); settings.addWidget(self.mode)
        for key in ('CROWN','MULTI','DENSE','RGB','AI3D','Hybrid','3D','AI'): self.mode.addItem('',key)
        self.params=[]
        for sv,en,lo,hi,val,step in [('Höjd (m)','Height (m)',.5,80,2.,.25),
                ('Avstånd (m)','Spacing (m)',.5,10,1.5,.25),('Utjämning (m)','Smoothing (m)',.25,2,.25,.25),
                ('Grönt (%)','Green (%)',0,100,25,5)]:
            settings.addWidget(self.register(QLabel(),sv,en)); sp=QDoubleSpinBox(); sp.setRange(lo,hi); sp.setValue(val); sp.setSingleStep(step); settings.addWidget(sp); self.params.append(sp)
        settings.addStretch()
        crown_row=QHBoxLayout(); adv.addLayout(crown_row)
        self.crown_controls=[]
        for name,eng,lo,hi,val,step in [('Slå ihop toppar (m)','Merge shallow peaks (m)',.1,3,.75,.1),
              ('Min. kronyta (m²)','Min. crown area (m²)',.25,25,2.,.25),
              ('Max. kronyta (m²)','Max. crown area (m²)',10,500,150,10)]:
            crown_row.addWidget(self.register(QLabel(),name,eng));sp=QDoubleSpinBox();sp.setRange(lo,hi);sp.setSingleStep(step);sp.setValue(val);crown_row.addWidget(sp);self.crown_controls.append(sp)
        self.use_ai=QCheckBox();self.use_ai.setChecked(False);crown_row.addWidget(self.register(self.use_ai,'AI som stöd','AI as support'))
        crown_row.addStretch()
        ai_row=QHBoxLayout(); adv.addLayout(ai_row)
        ai_row.addWidget(self.register(QLabel(),'AI-tröskel (%)','AI threshold (%)'))
        self.threshold=QSpinBox(); self.threshold.setRange(15,95); self.threshold.setValue(25); self.threshold.setSingleStep(5); ai_row.addWidget(self.threshold)
        ai_row.addWidget(self.register(QLabel(),'AI-skala (cm/pixel)','AI scale (cm/pixel)'))
        self.target=QSpinBox(); self.target.setRange(5,40); self.target.setValue(10); self.target.setSingleStep(5); ai_row.addWidget(self.target)
        ai_row.addWidget(self.register(QLabel(),'AI-ruta (px)','AI tile (px)')); self.patch=QComboBox()
        for n in (400,600,800,1000): self.patch.addItem(str(n),n)
        self.patch.setCurrentIndex(1); ai_row.addWidget(self.patch); ai_row.addStretch()
        self.dense_options=QWidget();dense_layout=QHBoxLayout(self.dense_options);dense_layout.setContentsMargins(0,0,0,0)
        dense_layout.addWidget(self.register(QLabel(),'Min. kronbredd (m, AI-ruta)','Min. crown width (m, AI box)'))
        self.dense_min_width=QDoubleSpinBox();self.dense_min_width.setRange(.5,12);self.dense_min_width.setDecimals(1);self.dense_min_width.setSingleStep(.5);self.dense_min_width.setValue(DEFAULT_CROWN_WIDTH_M)
        dense_layout.addWidget(self.dense_min_width);
        self.rgb_options=QWidget();rgb_layout=QHBoxLayout(self.rgb_options);rgb_layout.setContentsMargins(0,0,0,0)
        rgb_layout.addWidget(self.register(QLabel(),'Min. kronavstånd (m)','Min. crown spacing (m)'))
        self.rgb_spacing=QDoubleSpinBox();self.rgb_spacing.setRange(1.5,5);self.rgb_spacing.setDecimals(1);self.rgb_spacing.setSingleStep(.5);self.rgb_spacing.setValue(DEFAULT_SPACING);rgb_layout.addWidget(self.rgb_spacing)
        self.rgb_policy=QComboBox()
        for policy in (REVIEW_POLICY,GAP_POLICY,SEGMENT_POLICY,RECOVERY_POLICY,LEGACY_POLICY,LEARNED_POLICY,CONTEXT_POLICY):self.rgb_policy.addItem('',policy)
        if self.terrain_model:self.rgb_policy.setCurrentIndex(self.rgb_policy.findData(CONTEXT_POLICY))
        rgb_layout.addWidget(self.rgb_policy);rgb_layout.addStretch();adv.addWidget(self.rgb_options)
        dense_layout.addStretch();adv.addWidget(self.dense_options)
        filters=QHBoxLayout(); adv.addLayout(filters)
        self.filter_on=QCheckBox(); self.filter_on.setChecked(True); filters.addWidget(self.register(self.filter_on,'Byggnadsfilter','Building filter'))
        filters.addWidget(self.register(QLabel(),'Filterstyrka','Filter strength'))
        self.strength=QSpinBox(); self.strength.setRange(0,100); self.strength.setValue(70); self.strength.setSingleStep(10); self.strength.setSuffix(' %'); filters.addWidget(self.strength)
        filters.addStretch()
        legend=QHBoxLayout(); layout.addLayout(legend)
        for kind,sv,en in [(TREE,'Sannolika träd','Likely trees'),(UNCERTAIN,'Osäkra kandidater','Review candidates'),(BUILDING,'Bortsorterade byggnadskandidater','Excluded roof candidates')]:
            lab=QLabel('×'); lab.setStyleSheet(f'color:{COLORS[kind]};font-weight:bold;font-size:23px;'); legend.addWidget(lab); legend.addWidget(self.register(QLabel(),sv,en))
        legend.addStretch()
        self.review_button=QPushButton();self.review_button.clicked.connect(self.review_yellow);legend.addWidget(self.register(self.review_button,"Granska gula","Review yellow"))
        self.area_button=QPushButton();self.area_button.clicked.connect(self.toggle_area);legend.addWidget(self.area_button)
        self.area_cancel=QPushButton();self.area_cancel.clicked.connect(self.cancel_area);legend.addWidget(self.area_cancel)
        self.area_clear=QPushButton();self.area_clear.clicked.connect(self.clear_area);legend.addWidget(self.register(self.area_clear,"Rensa område","Clear area"))
        self.scene=QGraphicsScene(); self.view=View(self.scene); self.view.setBackgroundBrush(QColor('#202426')); layout.addWidget(self.view,1)
        self.zoom_out_btn=QPushButton("−");self.zoom_in_btn=QPushButton("+")
        for button,fn in ((self.zoom_out_btn,self.view.zoom_out),(self.zoom_in_btn,self.view.zoom_in)):
            button.setFixedWidth(36);button.setFocusPolicy(Qt.NoFocus);button.clicked.connect(fn);legend.insertWidget(legend.count()-3,button)
        self.fit_button=QPushButton();self.fit_button.clicked.connect(self.fit);legend.insertWidget(legend.count()-3,self.register(self.fit_button,'Anpassa vy','Fit view'))
        self.view.reverse_wheel=self.reverse_zoom.isChecked()
        self.reverse_zoom.toggled.connect(self.set_reverse_zoom)
        self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.hide(); layout.addWidget(self.progress)
        self.status=QLabel(); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.details=QLabel(); self.details.setWordWrap(True); layout.addWidget(self.details)
        self.area_line=QLabel();self.area_line.setWordWrap(True);layout.addWidget(self.area_line);self.area_line.hide()
        self.selection=QLabel();self.selection.setWordWrap(True);self.selection.hide();layout.addWidget(self.selection)
        hint=self.register(QLabel(),'Klick på rött kryss: trädinfo • Klick: lägg till/bekräfta • Dra: flytta kartan • Högerklick: ta bort • Scroll eller +/−: zoom',
            'Click red cross: tree info • Click: add/confirm • Drag: pan map • Right click: remove • Scroll or +/−: zoom'); hint.setWordWrap(True); layout.addWidget(hint)
        self.advanced.hide();self.auto.toggled.connect(self.update_controls)
        self.mode.currentIndexChanged.connect(self.update_controls); self.filter_on.toggled.connect(self.update_controls); self.use_ai.toggled.connect(self.update_controls)
        for c in (self.show_uncertain,self.show_buildings,self.show_boxes,self.show_crowns): c.toggled.connect(self.draw)
        self.profile.currentIndexChanged.connect(self.profile_changed)
        self.rgb_policy.currentIndexChanged.connect(self.update_controls)
        self.translate(); self.update_controls()

    def menu_button(self,layout,sv,en):
        button=QPushButton();menu=QMenu(button);button.setMenu(menu)
        layout.addWidget(self.register(button,sv,en))
        return button,menu
    def menu_action(self,menu,sv,en,handler):
        action=menu.addAction('');action.triggered.connect(handler)
        return self.register(action,sv,en)
    def check_action(self,menu,sv,en,checked):
        action=menu.addAction('');action.setCheckable(True);action.setChecked(checked)
        return self.register(action,sv,en)

    def profile_changed(self,*_):
        key=self.profile.currentData()
        if key in PROFILES:
            self.params[0].setValue(PROFILES[key][0])
            if self.mode.currentData() not in ('AI','MULTI','DENSE','RGB'):
                self.mode.setCurrentIndex(self.mode.findData('CROWN'));self.auto.setChecked(True)
            self.update_controls()
    def profile_label(self,key):
        info=PROFILES.get(key)
        return self.t(info[1],info[2]) if info else self.t('Anpassad','Custom')
    def toggle_advanced(self,checked):
        self.advanced.setVisible(checked);self.update_controls();self.refresh_status()
    def t(self,sv,en): return en if self.lang=='en' else sv
    def register(self,widget,sv,en): self.labels.append((widget,sv,en)); return widget
    def mode_name(self,key): return {'CROWN':self.t('Kronsegmentering','Crown segmentation'),'AI3D':'AI + 3D','Hybrid':self.t('Hybrid (snabb)','Hybrid (fast)'),'3D':'3D','AI':self.t('AI (manuell skala)','AI (manual scale)'),'MULTI':self.t('AI (flera skalor)','AI (multi-scale)'),'DENSE':self.t('Tät skog (AI)','Dense forest (AI)'),'RGB':self.t('Kronanalys (bild, experimentell)','Crown analysis (RGB, experimental)')}[key]
    def translate(self):
        self.setWindowTitle('TreeCount v0.10.2');
        for i in range(self.profile.count()):
            key=self.profile.itemData(i);self.profile.setItemText(i,f'{self.profile_label(key)} ({PROFILES[key][0]:g} m+)')
        self.ref_save.setText(self.t('Spara manuell referensräkning','Save manual reference count'))
        self.ref_compare.setText(self.t('Jämför med manuell referens','Compare with manual reference'))
        self.ref_area.setText(self.t('Öppna referensområde (utan kryss)','Open reference boundary (without marks)'))
        self.learning_menu.setTitle(self.t('Lokal träning','Local training'))
        self.reference_menu.setTitle(self.t('Referensräkning','Reference counts'))
        self.learn_reference.setText(self.t('Skapa träningsdata från manuell referens','Create training data from manual reference'))
        self.learn_reviewed.setText(self.t('Skapa träningsdata från granskad inventering','Create training data from reviewed inventory'))
        self.learn_fit.setText(self.t('Träna lokal kronmodell','Train local crown model'))
        self.land_sample.setText(self.t('Spara träningsområde för marktyp','Save terrain training plot'))
        self.land_fit.setText(self.t('Träna lokal markmodell','Train local terrain model'))
        self.land_load.setText(self.t('Välj tränad markmodell','Select trained terrain model'))
        self.context_crown_load.setText(self.t('Kombinera med tränad kronmodell','Combine with trained crown model'))
        self.context_crown_reset.setText(self.t('Använd standardkrondetektor','Use standard crown detector'))
        for i,(sv,en) in enumerate((('Detaljgranskning (0.9.7)','Detailed review (0.9.7)'),('Lokal lucksökning (experimentell)','Local gap search (experimental)'),('Kronkärnor (0.9.6)','Crown cores (0.9.6)'),('Kompletterande sökning (0.9.5)','Additional search (0.9.5)'),('Ursprunglig RGB','Original RGB'),('Tränad lokal modell (experimentell)','Trained local model (experimental)'),('Marktyp + kronor (lokal ML)','Terrain + crowns (local ML)'))):self.rgb_policy.setItemText(i,self.t(sv,en))
        for widget,sv,en in self.labels: widget.setText(self.t(sv,en))
        for spin in self.params+self.crown_controls+[self.dense_min_width,self.rgb_spacing]: spin.setLocale(QLocale("sv_SE" if self.lang=="sv" else "en_GB"))
        for i in range(self.mode.count()): self.mode.setItemText(i,self.mode_name(self.mode.itemData(i)))
        target='en' if self.lang=='sv' else 'sv'; self.flag.setIcon(flag_icon(target)); self.flag.setText(target.upper()); self.flag.setToolTip(self.t('Switch to English','Byt till svenska'))
        self.crown_controls[0].setToolTip(self.t('Högre värde slår ihop fler grunda höjdtoppar i samma krona.','Higher values merge more shallow peaks within a crown.'))
        self.crown_controls[1].setToolTip(self.t('Segment under denna yta sorteras bort och redovisas separat.','Smaller segments are excluded and reported separately.'))
        self.crown_controls[2].setToolTip(self.t('Större segment blir osäkra; gränsen begränsar också sammanslagning.','Larger segments are uncertain; this also limits merging.'))
        self.use_ai.setToolTip(self.t('DeepForest kan ge extra stöd åt en osäker krona men krävs inte för rött.','DeepForest can support an uncertain crown, but is not required for red.'))
        self.threshold.setToolTip(self.t('AI-poäng för rött. Inte en kalibrerad sannolikhet.','AI score required for red. Not a calibrated probability.'))
        self.target.setToolTip(self.t('Önskad markskala för georefererade bilder. Stora bilder kan begränsas av minnet.','Target ground sampling for georeferenced imagery. Large images may be capped.'))
        self.patch.setToolTip(self.t('Storlek på delbilder för DeepForest.','DeepForest inference tile size.'))
        self.filter_on.setToolTip(self.t('Takliknande ytor kan bli blå. Stark AI och takform i konflikt blir gult.','Roof-like surfaces can turn blue. Conflicting strong AI and roof evidence stays yellow.'))
        self.zoom_out_btn.setToolTip(self.t("Zooma ut (−)","Zoom out (−)"));self.zoom_in_btn.setToolTip(self.t("Zooma in (+)","Zoom in (+)"))
        self.zoom_out_btn.setAccessibleName(self.t("Zooma ut","Zoom out"));self.zoom_in_btn.setAccessibleName(self.t("Zooma in","Zoom in"))
        self.reverse_zoom.setToolTip(self.t("Ändra scrollriktning om musens eller styrplattans zoom känns omvänd.","Reverse wheel direction if mouse or trackpad zoom feels inverted."))
        self.update_inputs(); self.refresh_status(); self.update_controls();self.show_selection()
    def set_reverse_zoom(self,checked):
        self.prefs.setValue('reverse_wheel',bool(checked));self.view.reverse_wheel=bool(checked)
    def toggle_language(self):
        self.lang='en' if self.lang=='sv' else 'sv'; self.prefs.setValue('language',self.lang); self.translate()
    def update_controls(self,*_):
        mode=self.mode.currentData(); active=not self.busy; crown=mode=='CROWN'; multi=mode=='MULTI';dense=mode=='DENSE';rgb=mode=='RGB';current_scope=scope_matches(self.last_settings,self.area)
        ai=mode in ('AI','AI3D','MULTI','DENSE') or (crown and self.use_ai.isChecked())
        height=mode not in ('AI','MULTI','DENSE','RGB') or (multi and bool(self.chm)); hybrid=mode in ('AI3D','Hybrid','CROWN')
        auto=crown and self.auto.isChecked();self.auto.setEnabled(active and crown)
        if (auto or multi) and active and self.profile.currentData() in PROFILES:self.params[0].setValue(PROFILES[self.profile.currentData()][0])
        self.zoom_in_btn.setEnabled(self.img is not None);self.zoom_out_btn.setEnabled(self.img is not None)
        self.area_button.setText(self.t("Slutför område","Finish area") if self.drawing is not None else self.t("Avgränsa område","Draw area"));self.area_button.setEnabled(active and self.img is not None)
        self.area_cancel.setText(self.t("Avbryt","Cancel"));self.area_cancel.setVisible(self.drawing is not None);self.area_clear.setVisible(bool(self.area) and self.drawing is None);self.area_clear.setEnabled(active);self.session_meta.setEnabled(active and self.img is not None)
        self.mode.setEnabled(active);self.profile.setEnabled(active and height);self.advanced_button.setEnabled(active);self.session_button.setEnabled(active and self.drawing is None);self.session_save.setEnabled(active and self.last_settings is not None and current_scope);self.session_new.setEnabled(active and self.img is not None);self.session_reset.setEnabled(active and self.img is not None and (self.last_settings is not None or bool(self.points)))
        for action in (self.session_csv,self.session_geojson):
            action.setEnabled(active and self.img is not None and self.last_settings is not None and current_scope and self.drawing is None)
        self.review_button.setEnabled(active and self.img is not None and self.last_settings is not None and current_scope and self.drawing is None and any(p.kind==UNCERTAIN for p in self.inventory_points()))
        self.ref_save.setEnabled(active and self.img is not None and bool(self.area) and self.last_settings is None and self.drawing is None)
        self.ref_compare.setEnabled(active and self.img is not None and bool(self.area) and self.last_settings is not None and current_scope and not self.manual and self.drawing is None)
        self.ref_area.setEnabled(active and self.img is not None and self.drawing is None)
        self.learn_reference.setEnabled(active and self.img is not None and self.drawing is None)
        self.learn_reviewed.setEnabled(active and self.img is not None and bool(self.area) and self.last_settings is not None and current_scope and self.drawing is None and not any(p.kind==UNCERTAIN for p in self.inventory_points()))
        self.learn_fit.setEnabled(active and self.drawing is None)
        self.land_sample.setEnabled(active and self.img is not None and bool(self.area) and self.drawing is None)
        for action in (self.land_fit,self.land_load,self.context_crown_load,self.context_crown_reset):action.setEnabled(active and self.drawing is None)
        self.context_crown_reset.setEnabled(active and self.context_crown_model is not None)
        self.analyze_action.setText(self.t('Automatisk analys (aktuell metod)','Automatic analysis (current method)') if (auto or multi or dense or rgb) else self.t('Analysera med aktuella inställningar','Analyse with current settings'))
        self.auto_note.setText(self.t(('Markklassificering + kronor (lokal ML)' if self.rgb_policy.currentData()==CONTEXT_POLICY else 'Experimentell bildanalys: valt skogsområde') if rgb else 'Tät skog: valt område' if dense else 'AI i flera skalor' if multi else 'Automatiska inställningar' if auto else 'Manuella inställningar',('Terrain classification + crowns (local ML)' if self.rgb_policy.currentData()==CONTEXT_POLICY else 'Experimental RGB: selected forest') if rgb else 'Dense forest: selected area' if dense else 'Multi-scale AI' if multi else 'Automatic settings' if auto else 'Manual settings'))
        self.profile.setToolTip(self.t('Höjdgränser kräver en CHM.' if not height else 'Minsta trädhöjd.','Height limits require a CHM.' if not height else 'Minimum tree height.'))
        self.update_inputs()
        for i,p in enumerate(self.params): p.setEnabled(active and height and not auto and not multi and (i!=3 or mode in ('Hybrid','CROWN')))
        self.threshold.setEnabled(active and ai)
        for p in (self.target,self.patch): p.setEnabled(active and ai and not multi and not dense)
        for p in self.crown_controls:p.setEnabled(active and crown and not auto)
        self.use_ai.setEnabled(active and crown)
        self.filter_on.setEnabled(active and hybrid and not auto); self.strength.setEnabled(active and hybrid and not auto and self.filter_on.isChecked())
        ready=active and self.img is not None and self.drawing is None
        export_ready=ready and self.last_settings is not None and current_scope
        self.analysis_button.setEnabled(ready);self.analyze_action.setEnabled(ready)
        self.chm_open.setEnabled(ready)
        self.export_button.setEnabled(export_ready)
        for action in (self.pdf_action,self.image_export):action.setEnabled(export_ready)
        self.fit_button.setEnabled(self.img is not None)

        self.rgb_options.setVisible(rgb);self.rgb_spacing.setEnabled(active and rgb);self.rgb_policy.setEnabled(active and rgb)
        self.rgb_policy.setToolTip(self.t('Marktyp + kronor använder en tränad lokal markmodell för att filtrera sannolika felträffar. Välj Detaljgranskning för jämförelse.','Terrain + crowns uses a trained local terrain model to filter likely false detections. Choose Detailed review for comparison.'))
        self.rgb_spacing.setToolTip(self.t('Minsta avstånd mellan kroncentra. Minska om små kronor missas, öka om en krona får flera kryss. Inte en uppmätt krondiameter.','Minimum separation between crown centres. Reduce if small crowns are missed; increase if a crown has multiple crosses. Not a measured crown diameter.'))
        self.rgb_action.setEnabled(active and self.img is not None and self.drawing is None)
        self.rgb_action.setToolTip(self.t('Lokal experimentell sökning efter synliga kronor i valt skogsområde. Ingen AI-modell eller CHM krävs; metrisk GeoTIFF behövs.','Experimental local visible crown search in selected forest. No AI model or CHM required; needs a metric GeoTIFF.'))
        self.dense_options.setVisible(dense)
        self.dense_min_width.setEnabled(active and dense)
        self.dense_min_width.setToolTip(self.t('Minsta kortsida i AI-rutor på metriskt ortofoto. Inte en uppmätt krondiameter. Utan markskala väljer programmet en relativ gräns. Höj vid grenmarkeringar, sänk om små kronor missas.','Minimum short side of AI boxes on metric orthophotos. Not a measured crown diameter. Without ground scale a relative limit is used. Raise to reject branch detections; lower if small crowns are missed.'))
        self.dense_action.setEnabled(active and self.img is not None and self.drawing is None)
        self.dense_action.setToolTip(self.t('Analysera valt område med kronfilter och extra lucksökning. Enbart bild.','Analyse the selected area with crown filtering and an extra gap search. Image only.'))
    def update_inputs(self):
        self.inputs.setText(f'{self.t("Bild","Image")}: {Path(self.path).name if self.path else "–"}  |  CHM: {Path(self.chm).name if self.chm else "–"}'+(self.t('  ·  Uppskattad mark (experimentell)','  ·  Estimated ground (experimental)') if self.chm_source and 'Estimated ground' in self.chm_source else '')+
            (self.t('  ·  Utan höjdmodell: trädhöjd och höjdgränser kan inte bedömas.','  ·  No height model: tree heights and height thresholds are unavailable.') if self.img is not None and not self.chm else '')+
            (self.t('  ·  CHM används inte i detta bildläge.','  ·  CHM not used in this image mode.') if self.chm and self.mode.currentData() in ('AI','DENSE','RGB') else ''))
    def refresh_status(self):
        self.refresh_area()
        if self.busy: self.status.setText(self.t(*PHASES.get(self.phase,PHASES['start'])))
        elif self.img is None: self.status.setText(self.t('Öppna en bild eller ett WebODM-projekt under Projekt för att börja.','Open an image or WebODM project from the Project menu to begin.'))
        elif not scope_matches(self.last_settings,self.area):
            self.status.setText(self.t('Området har ändrats. Analysera igen innan du redigerar eller exporterar.','Area changed. Analyse again before editing or exporting.'));self.details.clear();return
        elif self.last_settings is None and not self.points:self.status.setText(self.t('Bilden är klar för analys.','Image ready for analysis.'))
        elif self.last_settings is None:self.status.setText(self.t(f'Manuella markeringar i området: {len(self.inventory_points())}',f'Manual marks in area: {len(self.inventory_points())}'))
        else:
            r,y,b=counts(self.inventory_points())
            pct=f' ({100*y/(r+y):.1f} %)' if r+y else ''
            self.status.setText(self.t(f'Sannolika träd: {r}  |  Osäkra: {y}{pct}  |  Byggnadskandidater: {b} (uteslutna)  |  Trädkandidater totalt: {r+y}',
              f'Likely trees: {r}  |  Review: {y}{pct}  |  Roof candidates: {b} (excluded)  |  Total tree candidates: {r+y}'))
        elapsed='' if self.last_seconds is None else self.t(f'  |  Analystid: {self.last_seconds:.1f} s',f'  |  Runtime: {self.last_seconds:.1f} s')
        if self.last_settings and self.last_settings['mode'] in ('AI','MULTI','DENSE','RGB') and not self.last_settings.get('chm_path'):
            elapsed+=self.t(' | Enbart bild: inga höjdmätningar',' | Image only: no height measurements')
        if not self.advanced_button.isChecked() and self.last_settings:
            heights=[p.height_m for p in self.inventory_points() if p.kind==TREE and p.height_m is not None];areas=[p.area_m2 for p in self.inventory_points() if p.kind==TREE and p.area_m2 is not None]
            extra=self.rgb_summary(self.last_stats) if self.last_settings['mode']=='RGB' else self.multi_summary(self.last_stats) if self.last_settings['mode'] in ('MULTI','DENSE') else ''
            if heights:extra+=self.t(f' | Medelhöjd: {sum(heights)/len(heights):.1f} m',f' | Mean height: {sum(heights)/len(heights):.1f} m')
            if areas:extra+=self.t(f' | Summerad kronyta: {sum(areas):.0f} m²',f' | Summed crown area: {sum(areas):.0f} m²')
            self.details.setText(self.t(f'Manuella ändringar: {self.manual} | Felmarginal: ej kalibrerad',f'Manual edits: {self.manual} | Error margin: not calibrated')+elapsed+extra);return
        self.details.setText(self.t(f'Manuella ändringar: {self.manual}  |  Felmarginal: ej kalibrerad',f'Manual edits: {self.manual}  |  Error margin: not calibrated')+elapsed+'  |  '+self.settings_text(self.last_settings)+self.stats_text(self.last_stats))
    def settings_text(self,s):
        if not s: return self.t('Ingen analys','No analysis')
        mode=s['mode']; a,b,c,d=s['params']; out=self.mode_name(mode)
        if s.get('auto'):out+=self.t(' (automatisk)',' (automatic)')+' – '+self.profile_label(s.get('profile'))
        if mode not in ('AI','MULTI','DENSE','RGB') or (mode=='MULTI' and s.get('chm_path')): out+=self.t(f': höjd {a:g} m, avstånd {b:g} m, utjämning {c:g} m',f': height {a:g} m, spacing {b:g} m, smoothing {c:g} m')
        if mode in ('Hybrid','CROWN'): out+=self.t(f', grönt {d:g} %',f', green {d:g} %')
        if mode=='CROWN':
            out+=self.t(f', sammanslagning {s["prominence"]:g} m, kronyta {s["min_area"]:g}–{s["max_area"]:g} m², AI-stöd {"på" if s["use_ai"] else "av"}',f', merge {s["prominence"]:g} m, crown area {s["min_area"]:g}–{s["max_area"]:g} m², AI support {"on" if s["use_ai"] else "off"}')
        if mode in ('AI3D','AI') or (mode=='CROWN' and s['use_ai']): out+=self.t(f', AI {s["threshold"]*100:g} %, skala {s["target"]*100:g} cm/px, ruta {s["patch"]} px',f', AI {s["threshold"]*100:g} %, scale {s["target"]*100:g} cm/px, tile {s["patch"]} px')
        if mode in ('AI3D','Hybrid','CROWN'):
            power=f'{s["strength"]} %' if s['filter'] else self.t('av','off'); out+=self.t(', byggnadsfilter ',', building filter ')+power
        if mode=='MULTI':
            out+=self.t(f' | AI-tröskel {s["threshold"]*100:g} %, målskalor 5/10/15 cm/px (om georefererad), ruta 800 px',
                        f' | AI threshold {s["threshold"]*100:g}%, target scales 5/10/15 cm/px (if georeferenced), tile 800 px')
            if not s.get('chm_path'):out+=self.t(' | Enbart bild – ingen höjdklassificering',' | Image only – no height classification')
            else:out+=self.t(f' | Grönt {d:g} %, sammanslagning {s["prominence"]:g} m, kronyta {s["min_area"]:g}–{s["max_area"]:g} m², byggnadsfilter {s["strength"]} %',f' | Green {d:g}%, merge {s["prominence"]:g} m, crown area {s["min_area"]:g}–{s["max_area"]:g} m², roof filter {s["strength"]}%')
        if mode=='RGB':
            method=s.get('rgb_policy',LEGACY_POLICY)
            if method==CONTEXT_POLICY:
                out+=self.t(' | Lokal tränad markmodell + kronkandidater; markfiltret kan missa träd',' | Local trained terrain model + crown candidates; filter can miss trees')
                if s.get('learned_model'):out+=self.t(' + tränad kronmodell',' + trained crown model')
            elif method==LEARNED_POLICY:out+=self.t(' | Tränad lokal modell (experimentell, ej kalibrerad)',' | Trained local model (experimental, uncalibrated)')
            elif method==GAP_POLICY:out+=self.t(' | Lokal lucksökning med detaljkontroll (nya fynd gula)',' | Local gap search with detailed checks (new detections yellow)')
            elif method==REVIEW_POLICY:out+=self.t(' | Detaljgranskning av osäkra kandidater (ej kalibrerad)',' | Detailed review of uncertain candidates (not calibrated)')
            if method in (SEGMENT_POLICY,REVIEW_POLICY,GAP_POLICY,CONTEXT_POLICY) and not s.get('learned_model'):out+=self.t(' | Bildbaserade kronkärnor (inte hela kronytor); dubblettkontroll',' | Image crown cores (not full crown areas); duplicate checks')
            elif method==RECOVERY_POLICY:out+=self.t(' | Kompletterande kronsökning',' | Additional crown search')
            elif method==LEGACY_POLICY:out+=self.t(' | Ursprunglig RGB-metod',' | Original RGB method')
            out+=self.t(f' | Synliga kronor, valt område, min. centrumavstånd {s.get("rgb_spacing",DEFAULT_SPACING):g} m; röda är starkare bildkandidater, inte verifierade träd. Ingen höjdmodell.',f' | Visible crowns, selected area, minimum centre spacing {s.get("rgb_spacing",DEFAULT_SPACING):g} m; red means stronger image candidate, not verified tree. No height model.')
        if mode=='DENSE':
            if s.get('dense_policy')=='crown_consensus':
                out+=self.t(f' | Valt område, AI {s["threshold"]*100:g} %, målskalor 6/10/15 cm/px, min. AI-rutbredd {s.get("dense_min_width",DEFAULT_CROWN_WIDTH_M):g} m vid metrisk bild (annars relativ), extra sökning: konsensus; ingen höjdmodell',f' | Selected area, AI {s["threshold"]*100:g}%, target scales 6/10/15 cm/px, min AI-box width {s.get("dense_min_width",DEFAULT_CROWN_WIDTH_M):g} m if metric (otherwise relative), gap search: consensus; no height model')
            else:out+=self.t(f' | Valt område + marginal, AI {s["threshold"]*100:g} %, målskalor 3/6/12 cm/px, extra 400 px-rutor (v0.9.1); ingen höjdmodell',f' | Selected area + buffer, AI {s["threshold"]*100:g}%, target scales 3/6/12 cm/px, extra 400 px windows (v0.9.1); no height model')
        if s.get('chm_source'):out+=' | CHM: '+s['chm_source']
        return out
    def multi_summary(self,s):
        if not s or 'multi_passes' not in s:return ''
        scales=s.get('multi_scales',[])
        scale_text='/'.join(f'{v:g}' for v in scales) if scales and all(v is not None for v in scales) else ''
        out=self.t(f' | AI: {s["multi_passes"]} olika skalor · {s["multi_duplicates"]} dubbletter sammanslagna · {s["multi_bridges"]} breda rutor undertryckta',
                   f' | AI: {s["multi_passes"]} distinct scales · {s["multi_duplicates"]} duplicates merged · {s["multi_bridges"]} broad boxes suppressed')
        if scale_text:out+=self.t(f' · faktisk skala {scale_text} cm/px',f' · actual scale {scale_text} cm/px')
        if 'dense_windows' in s:out+=self.t(f' · Lucksökning: {s["dense_windows"]} rutor, {s["dense_extra"]} extra gula vid analys',f' · Gap search: {s["dense_windows"]} windows, {s["dense_extra"]} additional review candidates at analysis')
        if 'dense_small' in s:
            out+=self.t(f' · {s["dense_small"]} små och {s["dense_fragments"]} misstänkta delkronrutor filtrerade',f' · {s["dense_small"]} small boxes and {s["dense_fragments"]} suspected crown-fragment boxes filtered')
        return out
    def rgb_summary(self,s):
        if s and 'terrain_input' in s:
            msg=self.t(f' | Lokal markmodell: {s["terrain_input"]} före filter, {s["terrain_removed"]} bortsorterade, {s["terrain_downgraded"]} till gula; {s["terrain_candidates"]} kvar (ej verifierat antal)',f' | Local terrain model: {s["terrain_input"]} before filter, {s["terrain_removed"]} excluded, {s["terrain_downgraded"]} downgraded; {s["terrain_candidates"]} retained (unverified count)')
            if s.get('terrain_seen_image') or s.get('learned_seen_image'):msg+=self.t(' · Träningsbild, ej oberoende test',' · Training image, not independent test')
            return msg
        if s and 'learned_candidates' in s:
            msg=self.t(f' | Lokal modell: {s["learned_candidates"]} kandidater; {s["learned_gsd_cm"]:g} cm/px; modell {s["learned_model_id"][:10]}',f' | Local model: {s["learned_candidates"]} candidates; {s["learned_gsd_cm"]:g} cm/px; model {s["learned_model_id"][:10]}')
            return msg+self.t(' · Träningsbild, ej oberoende test',' · Training image, not independent test') if s.get('learned_seen_image') else msg+self.t(' · Ej verifierat antal',' · Unverified count')
        if not s or 'rgb_raw' not in s:return ''
        out=self.t(f' | Experimentell RGB: {s["rgb_raw"]} råförslag, {s["rgb_suppressed"]} filtrerade/överlappande · {s["rgb_gsd_cm"]:g} cm/px; ej verifierat antal',f' | Experimental RGB: {s["rgb_raw"]} raw proposals, {s["rgb_suppressed"]} filtered/overlapping · {s["rgb_gsd_cm"]:g} cm/px; unverified count')
        if 'rgb_segment_outlines' in s and (s.get('rgb_segment_outlines') or s.get('rgb_segment_removed') or s.get('rgb_segment_added')):
            out+=self.t(f' · {s["rgb_segment_outlines"]} kronkärnor (ej hel kronyta), {s["rgb_segment_removed"]} möjliga dubbletter sammanslagna, {s["rgb_segment_added"]} extra segmentkandidater',f' · {s["rgb_segment_outlines"]} crown cores (not full canopy), {s["rgb_segment_removed"]} possible duplicates merged, {s["rgb_segment_added"]} extra segment candidates')
        if 'rgb_review_checked' in s:out+=self.t(f' · Detaljgranskade {s["rgb_review_checked"]}: {s["rgb_review_promoted"]} till röda, {s["rgb_review_rejected"]} bortfiltrerade · {s["rgb_review_gsd_cm"]} cm/px',f' · Reviewed {s["rgb_review_checked"]}: {s["rgb_review_promoted"]} promoted, {s["rgb_review_rejected"]} rejected · {s["rgb_review_gsd_cm"]} cm/px')
        if 'rgb_gap_added' in s:out+=self.t(f' · Lucksökning: {s["rgb_gap_checked"]} detaljkontrollerade, {s["rgb_gap_added"]} nya gula · {s["rgb_gap_gsd_cm"]:g} cm/px',f' · Gap search: {s["rgb_gap_checked"]} checked, {s["rgb_gap_added"]} new review candidates · {s["rgb_gap_gsd_cm"]:g} cm/px')
        if s.get('rgb_recovery',0):out+=self.t(f' · {s["rgb_recovery"]} extra gula vid analys',f' · {s["rgb_recovery"]} additional review candidates at analysis')
        return out
    def stats_text(self,s):
        if not s: return ''
        if 'rgb_raw' in s or 'learned_candidates' in s or 'terrain_input' in s:return self.rgb_summary(s)+self.t(' | Valt område med marginal.',' | Selected area with buffer.')
        if 'dense_windows' in s:return self.multi_summary(s)+self.t(' | Analys av valt område med marginal.',' | Selected area analysed with buffer.')
        if self.area: return self.multi_summary(s)+self.t(" | Analysstatistik gäller hela bilden; trädantal gäller valt område."," | Detection runs on the full image; counts refer to the selected area.")
        out=self.multi_summary(s)
        if 'crown_seeds' in s:
            out+=self.t(f'  |  Toppar: {s["crown_seeds"]} · sammanslagna: {s["crown_merged"]} · för små: {s["crown_removed_small"]}',f'  |  Peaks: {s["crown_seeds"]} · merged: {s["crown_merged"]} · too small: {s["crown_removed_small"]}')
            areas=[p.area_m2 for p in self.inventory_points() if p.kind==TREE and p.area_m2 is not None]
            heights=[p.height_m for p in self.inventory_points() if p.kind==TREE and p.height_m is not None]
            if heights:out+=self.t(f' · medelhöjd {sum(heights)/len(heights):.1f} m',f' · mean height {sum(heights)/len(heights):.1f} m')
            if areas:
                mean=sum(areas)/len(areas);diam=2*math.sqrt(mean/math.pi)
                out+=self.t(f' · uppskattad kronyta (röda): {sum(areas):.0f} m² · motsv. diameter {diam:.1f} m',f' · estimated crown area (red): {sum(areas):.0f} m² · equivalent diameter {diam:.1f} m')
            if 'ai_boxes' in s:out+=self.t(f' · AI-återklassificerade: {s["crown_ai_supported"]}',f' · AI-promoted: {s["crown_ai_supported"]}')
        if 'ai_boxes' in s:out+=self.t(f'  |  AI-rutor: {s["ai_boxes"]}',f'  |  AI boxes: {s["ai_boxes"]}')
        if 'ai_low_height' in s: out+=self.t(f' · saknar höjdstöd: {s["ai_low_height"]} · utanför: {s["ai_outside"]} · enbart höjd: {s["height_only"]}',f' · below height: {s["ai_low_height"]} · outside: {s["ai_outside"]} · height only: {s["height_only"]}')
        if 'actual_gsd' in s: out+=self.t(f' · faktisk AI-skala: {s["actual_gsd"]*100:.1f} cm/px',f' · actual AI scale: {s["actual_gsd"]*100:.1f} cm/px')
        return out
    def open_chm(self):
        start=str(Path(self.path).parent if self.path else Path.home()/'Downloads'); p,_=QFileDialog.getOpenFileName(self,self.t('Öppna höjdmodell (CHM)','Open height model (CHM)'),start,'GeoTIFF (*.tif *.tiff)')
        if p:
            self.chm=p;self.chm_source=chm_metadata(p)
            if self.mode.currentData() in ('RGB','MULTI','DENSE','AI'):self.mode.setCurrentIndex(self.mode.findData('CROWN'))
            self.update_controls();self.status.setText(self.t('CHM vald. Klicka Analysera.','CHM selected. Click Analyse.'))
    def preferred_image_mode(self,path):
        try:return 'RGB' if native_resolution(path) is not None else 'MULTI'
        except (ImportError,OSError,ValueError):return 'MULTI'
    def open(self):
        p,_=QFileDialog.getOpenFileName(self,self.t('Öppna bild','Open image'),str(Path.home()/'Downloads'),self.t('Bilder','Images')+' (*.jpg *.jpeg *.png *.tif *.tiff)')
        if p and self.load_image(p):self.mode.setCurrentIndex(self.mode.findData(self.preferred_image_mode(p)))
    def open_project(self):
        path=QFileDialog.getExistingDirectory(self,self.t('Välj WebODM-mappen','Select WebODM folder'),str(Path.home()/'Downloads'))
        if not path:return
        try:p=discover(path)
        except Exception as e:QMessageBox.warning(self,self.t('Projektfel','Project error'),str(e));return
        if self.load_image(str(p.ortho)):
            self.project=p;self.chm=str(p.chm) if p.chm else None;self.chm_source=chm_metadata(p.chm) if p.chm else None;self.mode.setCurrentIndex(self.mode.findData('CROWN' if self.chm else self.preferred_image_mode(str(p.ortho))));self.update_controls()
            self.status.setText(self.t('Projekt öppnat. Klicka Automatisk analys.','Project opened. Click Automatic analysis.'))
    def load_image(self,p):
        try:
            with Image.open(p) as original:
                im=(original if Path(p).suffix.lower() in ('.tif','.tiff') else ImageOps.exif_transpose(original)).convert('RGB')
            raw=im.tobytes(); q=QImage(raw,im.width,im.height,im.width*3,QImage.Format_RGB888); pix=QPixmap.fromImage(q)
            if pix.isNull(): raise ValueError('Unable to display image.')
            self.img,self.path=im,p;self.chm=None;self.chm_source=None;self.project=None; self.points=[];self.selected=None;self.show_selection(); self.manual=0; self.last_seconds=None; self.last_settings=None; self.last_stats={}; self.cache.clear()
            self.area=();self.drawing=None;self.area_key=None;self.area_cache=None;self.revision+=1;self.project_name=Path(p).stem;self.survey_date=date.today().isoformat()
            self.scene.clear(); self.overlay=[]; self.scene.addPixmap(pix); self.scene.setSceneRect(0,0,im.width,im.height)
            self.update_inputs(); self.update_controls(); self.draw(); self.fit();return True
        except Exception as e: QMessageBox.warning(self,self.t('Bildfel','Image error'),str(e));return False
    def fit(self):
        if self.img is not None:self.view.fit_map()
    def inventory_points(self):
        return [p for p in self.points if inside(self.area,p.x,p.y)] if self.area else self.points
    def area_metrics(self):
        if not scope_matches(self.last_settings,self.area):return Metrics(reason='scope_changed')
        if not self.area or not self.last_settings:return Metrics(reason='no_area')
        chm=self.last_settings.get('chm_path')
        key=(self.path,chm,self.area,self.revision)
        if key!=self.area_key:
            self.area_cache=measure(self.path,chm,self.area,self.points,*self.img.size)
            if self.last_settings['mode']=='RGB':
                from dataclasses import replace
                self.area_cache=replace(self.area_cache,canopy_pct=None)
            self.area_key=key
        return self.area_cache
    def refresh_area(self):
        if self.drawing is not None:
            self.area_line.setText(self.t(f"Klicka hörn på kartan ({len(self.drawing)} punkter). Dra: flytta kartan. Högerklick: ångra. Slutför område för att spara.",f"Click map corners ({len(self.drawing)} points). Drag: pan map. Right click: undo. Finish area to save."));self.area_line.show();return
        if not self.area:self.area_line.hide();return
        m=self.area_metrics()
        parts=[self.t("Valt område","Selected area")]
        if m.area_m2 is not None:parts.append(f"{m.area_m2/10000:.3f} ha")
        if m.density is not None:parts.append(self.t(f"{m.density:.1f} sannolika träd/ha",f"{m.density:.1f} likely trees/ha"))
        if m.canopy_pct is not None:parts.append(self.t(f"Karterad krontäckning ≈ {m.canopy_pct:.1f} %",f"Mapped canopy cover ≈ {m.canopy_pct:.1f}%"))
        if m.valid_pct is not None:parts.append(self.t(f"Datatäckning ≈ {m.valid_pct:.1f} %",f"Data coverage ≈ {m.valid_pct:.1f}%"))
        if m.reason=='scope_changed':parts.append(self.t('Analysera om området.','Reanalyse the area.'))
        elif m.reason=='no_geo':parts.append(self.t("Areal kräver GeoTIFF med projektion i meter.","Area requires a GeoTIFF projected in metres."))
        elif m.reason in ('low_coverage','coverage_error'):parts.append(self.t("Otillräcklig datatäckning: arealbaserade nyckeltal visas inte.","Insufficient data coverage: area-based indicators unavailable."))
        elif m.reason=='review_only':parts.append(self.t('Träd/ha visas inte: endast osäkra kandidater.','Trees/ha unavailable: review candidates only.'))
        elif m.reason=='no_area':parts.append(self.t("Analysera för nyckeltal.","Run analysis for metrics."))
        self.area_line.setText("  |  ".join(parts));self.area_line.show()
    def toggle_area(self):
        if self.busy or self.img is None:return
        if self.drawing is None:
            self.drawing=[];self.selected=None;self.show_selection();self.view.setFocus()
        else:
            try: self.area=polygon(self.drawing,*self.img.size)
            except ValueError:
                QMessageBox.information(self,self.t("Avgränsa område","Draw area"),self.t("Välj minst tre olika hörn utan korsande kanter.","Choose at least three distinct corners without crossing edges."));return
            self.drawing=None
        self.update_controls();self.draw()
    def cancel_area(self):
        self.drawing=None;self.update_controls();self.draw()
    def clear_area(self):
        self.area=();self.drawing=None;self.selected=None;self.show_selection();self.update_controls();self.draw()
    def reset_analysis(self):
        if self.busy or self.img is None:return
        if QMessageBox.question(self,self.t('Rensa analys','Clear analysis'),self.t(
            'Ta bort alla analysresultat och manuella markeringar? Bild, höjdmodell och avgränsning behålls.',
            'Remove analysis results and manual markers? Image, height model and boundary will be retained.'))!=QMessageBox.Yes:return
        self.points=[];self.selected=None;self.manual=0;self.last_settings=None;self.last_stats={};self.last_seconds=None
        self.cache.clear();self.revision+=1;self.area_key=None;self.area_cache=None
        self.show_selection();self.update_controls();self.draw()
    def new_project(self):
        if self.busy or self.img is None:return
        if QMessageBox.question(self,self.t('Nytt projekt','New project'),self.t(
            'Rensa projektet och börja om? Osparade resultat, avgränsning och projektuppgifter försvinner. Källfiler ändras inte.',
            'Clear project and start again? Unsaved results, boundary and project details will be lost. Source files will not change.'))!=QMessageBox.Yes:return
        self.view.cancel_pointer();self.scene.clear();self.overlay=[];self.img=self.path=self.chm=self.project=None
        self.chm_source=None;self.generated=False;self.points=[];self.selected=None;self.manual=0;self.last_settings=None
        self.last_stats={};self.last_seconds=None;self.cache.clear();self.worker=None;self.pending=None;self.area=();self.drawing=None
        self.area_key=None;self.area_cache=None;self.revision+=1;self.project_name='';self.survey_date=date.today().isoformat()
        self.view.resetTransform();self.scene.setSceneRect(0,0,0,0)
        self.mode.setCurrentIndex(self.mode.findData('CROWN'));self.show_selection();self.update_controls();self.refresh_status()
    def project_details(self):
        dialog=QDialog(self);dialog.setWindowTitle(self.t("Projektuppgifter","Project details"));form=QFormLayout(dialog)
        name=QLineEdit(self.project_name);name.setMaxLength(100);form.addRow(self.t("Projektnamn","Project name"),name)
        day=QDateEdit(QDate.fromString(self.survey_date,Qt.ISODate));day.setCalendarPopup(True);day.setDisplayFormat("yyyy-MM-dd");form.addRow(self.t("Inventeringsdatum","Inventory date"),day)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
        if dialog.exec()==QDialog.Accepted:self.project_name=name.text().strip() or Path(self.path).stem;self.survey_date=day.date().toString(Qt.ISODate)
    def shown(self):
        if not scope_matches(self.last_settings,self.area):return []
        return visible(self.inventory_points(),self.show_uncertain.isChecked(),self.show_buildings.isChecked())
    def draw(self,*_):
        if self.img is None:return
        if self.selected is not None and self.selected not in self.shown():self.selected=None;self.show_selection()
        for item in self.overlay:self.scene.removeItem(item)
        self.overlay=[]; paths={k:QPainterPath() for k in COLORS}; boxes={k:QPainterPath() for k in COLORS}; outlines={k:QPainterPath() for k in COLORS}; r=max(3,min(self.img.size)/250)
        for p in self.shown():
            path=paths[p.kind];x,y=p.x,p.y;path.moveTo(x-r,y-r);path.lineTo(x+r,y+r);path.moveTo(x-r,y+r);path.lineTo(x+r,y-r)
            if self.show_boxes.isChecked() and p.bbox:
                x1,y1,x2,y2=p.bbox; boxes[p.kind].addRect(x1,y1,x2-x1,y2-y1)
            if self.show_crowns.isChecked():
                for ring in p.contours:
                    if not ring:continue
                    outline=outlines[p.kind];outline.moveTo(*ring[0])
                    for xy in ring[1:]:outline.lineTo(*xy)
                    outline.closeSubpath()
        for kind in COLORS:
            for path,width in ((outlines[kind],1),(boxes[kind],1),(paths[kind],2)):
                if path.isEmpty():continue
                pen=QPen(QColor(COLORS[kind]));pen.setCosmetic(True);pen.setWidth(width);self.overlay.append(self.scene.addPath(path,pen))
        # A selected crown is highlighted independently of the visibility toggle.
        if self.selected is not None:
            p=self.selected;highlight=QPainterPath()
            for ring in p.contours:
                if not ring:continue
                highlight.moveTo(*ring[0])
                for xy in ring[1:]:highlight.lineTo(*xy)
                highlight.closeSubpath()
            if highlight.isEmpty():highlight.addEllipse(p.x-r*1.6,p.y-r*1.6,r*3.2,r*3.2)
            for color,width in (("#172326",5),("#ffffff",2)):
                pen=QPen(QColor(color));pen.setWidth(width);pen.setCosmetic(True);self.overlay.append(self.scene.addPath(highlight,pen))
        for poly,draft in ((self.area,False),(self.drawing,True)):
            if not poly:continue
            outline=QPainterPath();outline.moveTo(*poly[0])
            for xy in poly[1:]:outline.lineTo(*xy)
            if not draft:outline.closeSubpath()
            pen=QPen(QColor("#42e7e0"));pen.setWidth(2);pen.setCosmetic(True)
            if draft:pen.setStyle(Qt.DashLine)
            self.overlay.append(self.scene.addPath(outline,pen))
            if draft:
                for x,y in poly:self.overlay.append(self.scene.addEllipse(x-r*.5,y-r*.5,r,r,pen))
        self.refresh_status()
    def show_selection(self):
        p=self.selected
        if p is None:self.selection.hide();return
        kind={TREE:self.t('Sannolikt träd','Likely tree'),UNCERTAIN:self.t('Osäker kandidat','Review candidate'),BUILDING:self.t('Byggnadskandidat','Roof candidate')}[p.kind]
        height=f'{p.height_m:.1f} m' if p.height_m is not None else self.t('saknas','unavailable')
        area=f'{p.area_m2:.1f} m²' if p.area_m2 is not None else self.t('saknas','unavailable')
        score='' if p.score is None else self.t(f' | AI-poäng: {p.score*100:.0f} % (ej kalibrerad)',f' | AI score: {p.score*100:.0f}% (uncalibrated)')
        if p.source=='context_review':score+=self.t(' | Marktyp osäker – kontrollera trädet',' | Terrain conflict – review tree')
        if p.source.startswith('rgb_gap_'):score+=self.t(' | Ny kronkandidat från lucksökning (granska manuellt)',' | New crown candidate from gap search (review manually)')
        if p.source.startswith('rgb_review_'):score+=self.t(' | Uppgraderad efter detaljgranskning (ej verifierat träd)',' | Promoted after detailed review (not a verified tree)')
        self.selection.setText(self.t(f'{kind}  |  Uppskattad höjd: {height}  |  Kronyta: {area}',f'{kind}  |  Estimated height: {height}  |  Crown area: {area}')+score);self.selection.show()
    def edit(self,x,y,remove):
        if self.img is None or self.busy or not(0<=x<self.img.width and 0<=y<self.img.height):return
        if self.drawing is not None:
            if remove:
                if self.drawing:self.drawing.pop()
            elif len(self.drawing)<1000:self.drawing.append((x,y))
            self.draw();return
        if not scope_matches(self.last_settings,self.area) or not inside(self.area,x,y):return
        r=(6/max(self.view.transform().m11(),.0001) if self.last_settings is None else max(max(3,min(self.img.size)/250)*1.5,8/max(self.view.transform().m11(),.0001)));p=nearest(self.shown(),x,y,r)
        if remove:
            if p is None:return
            self.points.remove(p);self.selected=None
        elif p is None:
            self.selected=Candidate(x,y,TREE,source='manual');self.points.append(self.selected)
        elif p.kind!=TREE:
            self.selected=confirm(p);self.points[self.points.index(p)]=self.selected
        else:
            self.selected=p;self.show_selection();self.draw();return
        self.show_selection();self.manual+=1;self.revision+=1;self.update_controls();self.draw()
    def review_yellow(self):
        if self.img is None or self.busy or self.drawing is not None or not scope_matches(self.last_settings,self.area):return
        queue=sorted((p for p in self.inventory_points() if p.kind==UNCERTAIN),key=lambda p:(p.y,p.x))
        if not queue:return
        dialog=QDialog(self);dialog.setWindowTitle(self.t('Granska gula kandidater','Review yellow candidates'))
        layout=QVBoxLayout(dialog);info=QLabel();info.setWordWrap(True);layout.addWidget(info)
        picture=QLabel();picture.setAlignment(Qt.AlignCenter);layout.addWidget(picture)
        marked=QCheckBox(self.t('Visa markeringar','Show markers'));marked.setChecked(True);layout.addWidget(marked)
        note=QLabel(self.t('Gul ring = kandidaten du bedömer. Om du inte kan skilja ut en egen trädkrona, låt den vara osäker. Ändringar gäller den aktuella analysen direkt.','Yellow ring = candidate under review. If you cannot distinguish an individual crown, leave it uncertain. Edits apply to the current analysis immediately.'));note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout();layout.addLayout(row)
        try:native=native_resolution(self.path)
        except (ImportError,ValueError,OSError):native=None
        i=0;changed=0
        def display():
            if i>=len(queue):dialog.accept();return
            p=queue[i];info.setText(self.t(f'Kandidat {i+1} av {len(queue)} – {changed} ändrade hittills',f'Candidate {i+1} of {len(queue)} – {changed} edited so far'))
            im=review_preview(self.img,p,self.inventory_points(),native,marked.isChecked())
            q=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
            picture.setPixmap(QPixmap.fromImage(q))
        def decide(action):
            nonlocal i,changed
            if i>=len(queue):return
            p=queue[i]
            if action=='confirm' and p in self.points:
                self.points[self.points.index(p)]=confirm(p);changed+=1
            elif action=='remove' and p in self.points:
                self.points.remove(p);changed+=1
            i+=1;display()
        for sv,en,action in (('Bekräfta träd','Confirm tree','confirm'),('Ta bort','Remove','remove'),('Låt vara osäker','Leave uncertain','skip')):
            button=QPushButton(self.t(sv,en));button.setAutoDefault(False);button.clicked.connect(lambda checked=False,a=action:decide(a));row.addWidget(button)
        close=QPushButton(self.t('Avsluta','Close'));close.setAutoDefault(False);close.clicked.connect(dialog.reject);row.addWidget(close)
        marked.toggled.connect(lambda _:display());display();dialog.exec()
        if changed:
            self.manual+=changed;self.revision+=1;self.selected=None;self.show_selection();self.update_controls();self.draw()
    def prepare_height(self):
        box=QMessageBox(self);box.setWindowTitle(self.t('Höjdmodell','Height model'));box.setText(self.t('Välj hur du vill fortsätta.','Choose how to continue.'))
        existing=box.addButton(self.t('Öppna befintlig CHM','Open existing CHM'),QMessageBox.AcceptRole)
        create=None
        if self.project and self.project.can_generate:create=box.addButton(self.t('Skapa CHM från projektet','Create CHM from project'),QMessageBox.ActionRole)
        ai=box.addButton(self.t('Enbart bild (AI i flera skalor)','Image only (multi-scale AI)'),QMessageBox.ActionRole)
        box.addButton(QMessageBox.Cancel);box.exec();clicked=box.clickedButton()
        if clicked is existing:
            self.open_chm();return bool(self.chm)
        elif create is not None and clicked is create:
            if not (self.project.dsm and self.project.dtm):
                if QMessageBox.question(self,self.t('Höjdmodell från punktmoln','Height model from point cloud'),self.t('Om klassad mark saknas uppskattas terrängen. Höjder kan bli fel där marken inte syns, särskilt i tät skog. Fortsätta?','Without classified ground, terrain is estimated. Heights may be wrong where ground is hidden, especially in dense forest. Continue?'))!=QMessageBox.Yes:return False
            target,_=QFileDialog.getSaveFileName(self,self.t('Spara ny höjdmodell','Save new height model'),str(self.project.ortho.parent/'treecount_chm.tif'),'GeoTIFF (*.tif)')
            if not target:return False
            if not target.lower().endswith('.tif'):target+='.tif'
            self.busy=True;self.generated=False;self.phase='chm';self.update_controls();self.progress.show();self.refresh_status()
            self.worker=CHMWorker(self.project,target);self.worker.done.connect(self.height_ready);self.worker.error.connect(self.fail);self.worker.phase.connect(self.set_phase);self.worker.finished.connect(self.height_finished);self.worker.start()
        elif clicked is ai:
            if QMessageBox.question(self,self.t('AI-analys','AI analysis'),self.t('DeepForest kör lokalt men modellvikterna kan behöva hämtas första gången. Fortsätta?','DeepForest runs locally but may download weights on the first run. Continue?'))==QMessageBox.Yes:
                self.mode.setCurrentIndex(self.mode.findData('MULTI'));return True
        return False
    def height_ready(self,out):
        self.chm,self.chm_source=out;self.generated=True;self.update_inputs()
    def height_finished(self):
        self.busy=False;self.progress.hide();self.update_controls();self.refresh_status()
        if self.generated:QTimer.singleShot(0,self.analyze)
    def start_rgb(self):
        if self.img is None or self.busy or self.drawing is not None:return
        self.mode.setCurrentIndex(self.mode.findData('RGB'));self.analyze()
    def start_dense(self):
        if self.img is None or self.busy or self.drawing is not None:return
        self.mode.setCurrentIndex(self.mode.findData('DENSE'))
        self.analyze()
    def analyze(self):
        if self.img is None or self.busy:return
        mode=self.mode.currentData()
        if mode in ('DENSE','RGB') and not self.area:
            QMessageBox.information(self,self.t('Avgränsa inventeringsområde','Draw inventory area'),self.t('Avgränsa inventeringsområdet först. Klicka hörn, slutför området och tryck sedan på vald analys.','Draw the inventory boundary first. Click corners, finish the area and then press the chosen analysis.'));self.toggle_area();return
        if mode not in ('AI','MULTI','DENSE','RGB') and not self.chm:
            if not self.prepare_height():return
            mode=self.mode.currentData()
        if self.manual and QMessageBox.question(self,self.t('Ny analys','New analysis'),self.t('Ny analys ersätter manuella ändringar. Fortsätta?','New analysis replaces manual edits. Continue?'))!=QMessageBox.Yes:return
        self.pending={'mode':mode,'params':[v.value() for v in self.params],
                      'target':self.target.value()/100,'patch':self.patch.currentData(),
                      'threshold':self.threshold.value()/100,'filter':mode in ('AI3D','Hybrid','CROWN','MULTI') and self.filter_on.isChecked(),'strength':self.strength.value(),
                      'prominence':self.crown_controls[0].value(),'min_area':self.crown_controls[1].value(),'max_area':self.crown_controls[2].value(),'use_ai':self.use_ai.isChecked(),'auto':mode=='CROWN' and self.auto.isChecked(),'chm_source':self.chm_source if mode not in ('AI','DENSE','RGB') else None,'chm_path':self.chm if mode not in ('AI','DENSE','RGB') else None,'profile':self.profile.currentData() if (mode=='CROWN' and self.auto.isChecked()) or (mode=='MULTI' and self.chm) else 'custom'}
        if mode=='RGB':self.pending.update(analysis_area=self.area,rgb_policy=self.rgb_policy.currentData(),rgb_spacing=self.rgb_spacing.value())
        if mode=='RGB' and self.pending['rgb_policy']==CONTEXT_POLICY:
            if self.terrain_model is None:
                self.choose_land()
                if self.terrain_model is None:return
            self.pending['terrain_model']=self.terrain_model
            if self.context_crown_model is not None:self.pending['learned_model']=self.context_crown_model
        if mode=='RGB' and self.pending['rgb_policy']==LEARNED_POLICY:
            model_path,_=QFileDialog.getOpenFileName(self,self.t('Öppna tränad lokal modell','Open trained local model'),str(Path.home()/'Downloads'),'TreeCount model (*.tcmodel)')
            if not model_path:return
            try:self.pending['learned_model']=load_model(model_path)
            except Exception as e:QMessageBox.warning(self,self.t('Modellfel','Model error'),str(e));return
        if mode=='DENSE':self.pending.update(analysis_area=self.area,dense_policy='crown_consensus',dense_min_width=self.dense_min_width.value())
        if mode=='CROWN' and not self.pending['auto'] and self.pending['min_area']>self.pending['max_area']:
            QMessageBox.warning(self,self.t('Fel kronyta','Invalid crown area'),self.t('Minsta kronyta måste vara mindre än eller lika med största.','Min crown area must be no greater than max.'));return
        self.busy=True;self.phase='start';self.update_controls();self.progress.show();self.refresh_status();self.started=perf_counter()
        self.worker=Worker(self.img,self.path,self.chm,self.pending,self.cache)
        self.worker.done.connect(self.result);self.worker.error.connect(self.fail);self.worker.phase.connect(self.set_phase);self.worker.finished.connect(self.finished);self.worker.start()
    def set_phase(self,phase):self.phase=phase;self.refresh_status()
    def result(self,r):
        self.points=r.points;self.revision+=1;self.selected=None;self.show_selection();self.manual=0;self.last_settings=self.pending;self.last_stats=r.stats;self.last_seconds=perf_counter()-self.started
        if self.pending.get('auto') or (self.pending['mode']=='MULTI' and self.pending.get('chm_path')):
            for spin,value in zip(self.params,self.pending['params']):spin.setValue(value)
            for spin,key in zip(self.crown_controls,['prominence','min_area','max_area']):spin.setValue(self.pending[key])
            self.strength.setValue(self.pending['strength']);self.filter_on.setChecked(self.pending['filter'])
    def fail(self,e):QMessageBox.warning(self,self.t('Analysfel','Analysis error'),e)
    def finished(self):self.busy=False;self.progress.hide();self.update_controls();self.draw()
    def save_session_dialog(self):
        if not self.last_settings or self.busy or not scope_matches(self.last_settings,self.area):return
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara TreeCount-projekt','Save TreeCount project'),'inventering.treecount','TreeCount (*.treecount)')
        if not p:return
        if not p.endswith('.treecount'):p+='.treecount'
        try:save_session(p,self.path,self.last_settings.get('chm_path'),self.points,self.last_settings,self.last_stats,self.manual,self.last_seconds,{'crowns':self.show_crowns.isChecked(),'yellow':self.show_uncertain.isChecked(),'blue':self.show_buildings.isChecked(),'boxes':self.show_boxes.isChecked(),'area':self.area,'project_name':self.project_name,'survey_date':self.survey_date})
        except Exception as e:QMessageBox.warning(self,self.t('Projektfel','Project error'),str(e))
    def open_session(self):
        if self.busy:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Öppna TreeCount-projekt','Open TreeCount project'),str(Path.home()/'Downloads'),'TreeCount (*.treecount)')
        if not p:return
        try:
            d=load_session(p);s=d['settings']
            if not self.load_image(d['image']):return
            if s.get('rgb_policy')==CONTEXT_POLICY:
                self.terrain_model=s['terrain_model'];self.context_crown_model=s.get('learned_model')
            self.chm=d['chm'];self.chm_source=s.get('chm_source');self.points=d['points'];self.last_settings=s;self.last_stats=d['stats'];self.manual=d['manual'];self.last_seconds=d['seconds']
            meta=d['overlays'];self.area=polygon(meta['area'],*self.img.size) if meta.get('area') else ();self.project_name=str(meta.get('project_name',self.project_name))[:100];self.survey_date=date.fromisoformat(meta.get('survey_date',self.survey_date)).isoformat();self.revision+=1
            self.profile.blockSignals(True);self.profile.setCurrentIndex(max(0,self.profile.findData(s.get('profile'))));self.profile.blockSignals(False)
            self.mode.setCurrentIndex(self.mode.findData(s['mode']));self.auto.setChecked(bool(s.get('auto')))
            for spin,value in zip(self.params,s['params']):spin.setValue(value)
            for spin,key in zip(self.crown_controls,['prominence','min_area','max_area']):spin.setValue(s[key])
            self.filter_on.setChecked(bool(s['filter']));self.strength.setValue(s['strength']);self.use_ai.setChecked(bool(s['use_ai']));self.target.setValue(round(s['target']*100));self.threshold.setValue(round(s['threshold']*100));self.patch.setCurrentIndex(max(0,self.patch.findData(s['patch'])))
            self.dense_min_width.setValue(s.get('dense_min_width',DEFAULT_CROWN_WIDTH_M));self.rgb_spacing.setValue(s.get('rgb_spacing',DEFAULT_SPACING));self.rgb_policy.setCurrentIndex(max(0,self.rgb_policy.findData(s.get('rgb_policy',LEGACY_POLICY) if s['mode']=='RGB' else REVIEW_POLICY)))
            for name,box in [('crowns',self.show_crowns),('yellow',self.show_uncertain),('blue',self.show_buildings),('boxes',self.show_boxes)]:box.setChecked(bool(d['overlays'].get(name)))
            self.update_inputs();self.update_controls();self.draw()
        except Exception as e:QMessageBox.warning(self,self.t('Projektfel','Project error'),str(e))
    def save_reference_dialog(self):
        if self.busy or self.img is None or not self.area or self.last_settings is not None or self.drawing is not None:return
        if QMessageBox.question(self,self.t('Manuell referens','Manual reference'),self.t(
            'Har du markerat varje synlig trädkrona inom området, utan att utgå från automatiska kryss? Referensen används för oberoende jämförelse. Även noll träd kan vara ett giltigt resultat.',
            'Have you independently marked every visible crown inside the area, without using automatic crosses? The reference will be used for independent comparison. Zero trees can also be valid.'))!=QMessageBox.Yes:return
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara manuell referens','Save manual reference'),'referens.tcref','TreeCount reference (*.tcref)')
        if not p:return
        try:save_reference(p if p.endswith('.tcref') else p+'.tcref',self.path,self.img.size,self.area,self.inventory_points())
        except Exception as e:QMessageBox.warning(self,self.t('Referensfel','Reference error'),str(e))
    def compare_reference(self):
        if self.busy or self.img is None or not self.area or not self.last_settings or self.manual or not scope_matches(self.last_settings,self.area) or self.drawing is not None:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Öppna manuell referens','Open manual reference'),str(Path.home()/'Downloads'),'TreeCount reference (*.tcref)')
        if not p:return
        try:
            if ((self.last_settings.get('learned_model') and training_image(self.last_settings['learned_model'],self.path)) or self.last_stats.get('terrain_seen_image')):
                raise ValueError(self.t('Denna bild ingick i träningen. Välj ett oberoende ortofoto från en annan flygning för utvärdering.','This image was used for training. Use an independent orthophoto from another flight for evaluation.'))
            ref,_=load_reference(p,self.path,self.img.size,self.area)
            red,all_=evaluate_inventory(self.path,self.img.size,self.area,ref,self.inventory_points())
            def pct(v):return '–' if v is None else f'{100*v:.1f} %'
            def line(title,r):
                return title+'\n'+self.t(f'Träffar: {r["matched"]} | Omatchade kryss: {r["unmatched"]} | Missade: {r["missed"]}\nPrecision: {pct(r["precision"])} | Täckningsgrad (recall): {pct(r["recall"])} | F1: {pct(r["f1"])}',f'Matches: {r["matched"]} | Unmatched crosses: {r["unmatched"]} | Missed: {r["missed"]}\nPrecision: {pct(r["precision"])} | Recall: {pct(r["recall"])} | F1: {pct(r["f1"])}')
            QMessageBox.information(self,self.t('Jämförelse med referens','Reference comparison'),self.t(f'Manuell referens: {len(ref)} synliga kronor. Max matchavstånd: {TOLERANCE_M:g} m, en-till-en.','Manual reference: '+str(len(ref))+' visible crowns. Maximum matching distance: '+str(TOLERANCE_M)+' m, one-to-one.')+'\n\n'+line(self.t('Röda kryss','Red crosses'),red)+'\n\n'+line(self.t('Röda + gula kryss','Red + yellow crosses'),all_)+self.t('\n\nGäller detta område och denna manuella referens, inte en generell felmarginal.','\n\nApplies to this area and manual reference, not a general error margin.'))
        except Exception as e:QMessageBox.warning(self,self.t('Referensfel','Reference error'),str(e))
    def open_reference_area(self):
        if self.busy or self.img is None or self.drawing is not None:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Öppna referensens exakta avgränsning','Open exact reference boundary'),str(Path.home()/'Downloads'),'TreeCount reference (*.tcref)')
        if not p:return
        try:
            _,area=load_reference(p,self.path,self.img.size)
            self.area=area;self.revision+=1;self.update_controls();self.draw()
        except Exception as e:QMessageBox.warning(self,self.t('Referensfel','Reference error'),str(e))
    def _learning_job(self,job):
        self.busy=True;self.phase='learn_features';self.update_controls();self.progress.show();self.refresh_status()
        self.worker=LearningWorker(job);self.worker.phase.connect(self.set_phase);self.worker.error.connect(self.fail)
        self.worker.done.connect(self.learning_done);self.worker.finished.connect(self.finished);self.worker.start()
    @Slot(object)
    def learning_done(self,stats):
        if stats[0]=='land_packet':
            QMessageBox.information(self,self.t('Markexempel sparat','Terrain example saved'),self.t('Rita fler enhetliga områden av olika marktyper. Träna markmodellen när exemplen är sparade.','Draw more homogeneous areas of different terrain types. Train the terrain model after saving the examples.'))
        elif stats[0]=='land_model':
            self.terrain_model=stats[1]
            self.rgb_policy.setCurrentIndex(self.rgb_policy.findData(CONTEXT_POLICY))
            QMessageBox.information(self,self.t('Markmodell tränad','Terrain model trained'),self.t('Modellen är aktiv för Marktyp + kronor. Testa på ett annat ortofoto; träffsäkerheten är inte verifierad.','The model is active for Terrain + crowns. Evaluate on another orthophoto; accuracy is not verified.'))
        elif stats[0]=='packet':
            n=stats[1]
            QMessageBox.information(self,self.t('Träningsdata sparade','Training data saved'),self.t(f'{n} annoterade kronor. Spara fler granskade områden och välj sedan Träna lokal modell.',f'{n} annotated crowns. Save more reviewed plots and then choose Train local model.'))
        else:
            _,n,plots,images=stats
            QMessageBox.information(self,self.t('Modell tränad','Model trained'),self.t(f'{n} kronor, {plots} områden, {images} olika bildfiler. Välj Tränad lokal modell under avancerade RGB-inställningar. Utvärdera på ett annat foto; träffsäkerheten är ännu inte verifierad.',f'{n} crowns, {plots} plots, {images} distinct image files. Select Trained local model in advanced RGB settings. Evaluate on another photo; accuracy is not yet verified.'))
    def choose_land(self):
        if self.busy:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Välj lokal markmodell','Select local terrain model'),str(Path.home()/'Downloads'),'TreeCount land model (*.tclmodel)')
        if not p:return
        try:
            self.terrain_model=load_land_model(p)
            self.rgb_policy.setCurrentIndex(self.rgb_policy.findData(CONTEXT_POLICY))
        except Exception as e:QMessageBox.warning(self,self.t('Modellfel','Model error'),str(e))
    def choose_context_crown(self):
        if self.busy:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Välj tränad kronmodell','Select trained crown model'),str(Path.home()/'Downloads'),'TreeCount model (*.tcmodel)')
        if not p:return
        try:
            self.context_crown_model=load_model(p)
            self.rgb_policy.setCurrentIndex(self.rgb_policy.findData(CONTEXT_POLICY));self.update_controls()
        except Exception as e:QMessageBox.warning(self,self.t('Modellfel','Model error'),str(e))
    def reset_context_crown(self):
        self.context_crown_model=None;self.update_controls()
    def training_land(self):
        if self.busy or self.img is None or not self.area or self.drawing is not None:return
        names=[self.t(sv,en) for sv,en in [('Trädkronor','Tree canopy'),('Åker','Cropland'),('Gräs / öppen mark','Grass / open ground'),('Byggnad / väg','Building / road'),('Vatten','Water')]]
        choice,ok=QInputDialog.getItem(self,self.t('Marktyp','Terrain class'),self.t('Vilken marktyp täcker hela det valda området? Undvik blandade ytor.','Which terrain type covers the entire selected area? Avoid mixed surfaces.'),names,0,False)
        if not ok:return
        label=LAND_CLASSES[names.index(choice)]
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara markexempel','Save terrain example'),label+'.tcland','TreeCount terrain samples (*.tcland)')
        if not p:return
        if not p.lower().endswith('.tcland'):p+='.tcland'
        img,path,area=self.img,self.path,self.area
        def job(progress):
            d=land_packet(img,path,area,label,progress=progress);save_land_packet(p,d);return ('land_packet',)
        self._learning_job(job)
    def train_land(self):
        if self.busy:return
        paths,_=QFileDialog.getOpenFileNames(self,self.t('Välj markexempel (minst två separata skogs- och åkerytor)','Select terrain examples (at least two separate canopy and crop plots)'),str(Path.home()/'Downloads'),'TreeCount terrain samples (*.tcland)')
        if not paths:return
        if len(paths)>64:
            QMessageBox.warning(self,self.t('För många filer','Too many files'),self.t('Välj högst 64 markexempel.','Select at most 64 terrain examples.'));return
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara lokal markmodell','Save local terrain model'),'terrain.tclmodel','TreeCount land model (*.tclmodel)')
        if not p:return
        if not p.lower().endswith('.tclmodel'):p+='.tclmodel'
        def job(progress):
            progress('learn_train');model=fit_land(load_land_packet(path) for path in paths);save_land_model(p,model)
            return ('land_model',model)
        self._learning_job(job)
    def _packet_target(self):
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara träningsdata lokalt','Save training data locally'),'skog.tcdata','TreeCount training data (*.tcdata)')
        return (p if p.lower().endswith('.tcdata') else p+'.tcdata') if p else None
    def _make_training_packet(self,centres,source,ref_area=None):
        output=self._packet_target()
        if not output:return
        image,path,area=self.img,self.path,ref_area if ref_area is not None else self.area
        def job(progress):
            d=packet_from_plot(image,path,area,centres,source=source,progress=progress);save_packet(output,d);return ('packet',d['crowns'])
        self._learning_job(job)
    def training_reference(self):
        if self.busy or self.img is None or self.drawing is not None:return
        p,_=QFileDialog.getOpenFileName(self,self.t('Öppna manuell referens för bilden','Open manual reference for image'),str(Path.home()/'Downloads'),'TreeCount reference (*.tcref)')
        if not p:return
        try:
            ref,area=load_reference(p,self.path,self.img.size)
            self._make_training_packet(ref,'independent_manual',area)
        except Exception as e:QMessageBox.warning(self,self.t('Referensfel','Reference error'),str(e))
    def training_reviewed(self):
        if self.busy or self.img is None or not self.area or not self.last_settings or not scope_matches(self.last_settings,self.area):return
        pts=self.inventory_points()
        if any(p.kind==UNCERTAIN for p in pts):return
        if QMessageBox.question(self,self.t('Kontrollera hela området','Verify entire area'),self.t('Har du granskat VARJE markerad krona, lagt till även missade kronor och tagit bort alla fel? Använd bara egna eller tillåtna annoteringar; inte råa markeringar från AI. Detta blir träningsdata, inte oberoende facit.','Have you checked EVERY crown, added missed crowns and removed all errors? Use only your own or permitted annotations, not raw AI marks. This is training data, not independent ground truth.'))!=QMessageBox.Yes:return
        self._make_training_packet([(p.x,p.y) for p in pts if p.kind==TREE],'reviewed_inventory')
    def train_local(self):
        if self.busy:return
        paths,_=QFileDialog.getOpenFileNames(self,self.t('Välj granskade träningsområden','Select reviewed training plots'),str(Path.home()/'Downloads'),'TreeCount training data (*.tcdata)')
        if not paths:return
        if len(paths)>64:
            QMessageBox.warning(self,self.t('För många filer','Too many files'),self.t('Välj högst 64 träningsområden.','Select at most 64 training plots.'));return
        out,_=QFileDialog.getSaveFileName(self,self.t('Spara tränad modell','Save trained model'),'treecount.tcmodel','TreeCount model (*.tcmodel)')
        if not out:return
        if not out.lower().endswith('.tcmodel'):out+='.tcmodel'
        def job(progress):
            progress('learn_train');model=fit_learning(load_packet(p) for p in paths);save_model(out,model);return ('model',model['crowns'],model['plots'],len(model['training_images']))
        self._learning_job(job)
    def marked(self,max_size=None):
        im=self.img.copy() if max_size is None else ImageOps.contain(self.img,(max_size,max_size));d=ImageDraw.Draw(im);sx,sy=im.width/self.img.width,im.height/self.img.height;r=max(3,min(im.size)//250)
        for p in self.shown():
            x,y=p.x*sx,p.y*sy;c=COLORS[p.kind];width=max(2,r//3)
            if self.show_boxes.isChecked() and p.bbox:
                x1,y1,x2,y2=p.bbox;d.rectangle((x1*sx,y1*sy,x2*sx,y2*sy),outline=c,width=width)
            if self.show_crowns.isChecked():
                for ring in p.contours:
                    if len(ring)>1:d.line([(a*sx,b*sy) for a,b in ring],fill=c,width=width)
            d.line((x-r,y-r,x+r,y+r),fill=c,width=width);d.line((x-r,y+r,x+r,y-r),fill=c,width=width)
        if self.area:
            d.line([(x*sx,y*sy) for x,y in self.area+(self.area[0],)],fill="#42e7e0",width=max(2,r//2))
        return im
    def export_inventory(self,fmt):
        if self.busy or self.img is None or self.last_settings is None or not scope_matches(self.last_settings,self.area) or self.drawing is not None:return
        suffix='.'+fmt
        p,_=QFileDialog.getSaveFileName(self,self.t('Exportera alla kandidater i inventeringsområdet','Export all inventory candidates'),'treecount'+suffix,f'{fmt.upper()} (*{suffix})')
        if not p:return
        try:
            target=p if p.lower().endswith(suffix) else p+suffix
            if fmt=='geojson' and Path(self.path).suffix.lower() not in ('.tif','.tiff'):
                raise ValueError(self.t('GeoJSON kräver en georefererad TIFF. Använd CSV för pixelkoordinater.','GeoJSON requires a georeferenced TIFF. Use CSV for pixel coordinates.'))
            write_inventory(target,self.path,self.img.size,self.inventory_points(),self.last_settings['mode'],fmt)
        except Exception as e:QMessageBox.warning(self,self.t('Exportfel','Export error'),str(e))
    def export(self):
        if self.img is None or not scope_matches(self.last_settings,self.area):return
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara synliga markeringar','Save visible markers'),'treecount.png','PNG (*.png)')
        if p:
            try:self.marked().save(p if p.lower().endswith('.png') else p+'.png')
            except Exception as e:QMessageBox.warning(self,self.t('Exportfel','Export error'),str(e))
    def pdf(self):
        if self.img is None or not scope_matches(self.last_settings,self.area):return
        p,_=QFileDialog.getSaveFileName(self,self.t('Spara PDF','Save PDF'),'treecount.pdf','PDF (*.pdf)')
        if not p:return
        try:
            write_report(p if p.lower().endswith('.pdf') else p+'.pdf',self.marked(2400),self.inventory_points(),self.area_metrics(),bool(self.area),
                self.project_name,self.survey_date,Path(self.path).name,self.settings_text(self.last_settings)+(self.rgb_summary(self.last_stats) if self.last_settings.get('mode')=='RGB' else self.multi_summary(self.last_stats)),self.manual,self.lang,
                self.show_uncertain.isChecked(),self.show_buildings.isChecked(),self.show_crowns.isChecked(),self.show_boxes.isChecked(),focused=self.last_settings.get('mode') in ('DENSE','RGB'),rgb_cores=self.last_settings.get('mode')=='RGB')
        except Exception as e:QMessageBox.warning(self,self.t('PDF-fel','PDF error'),str(e))
    def closeEvent(self,e):
        if self.busy:QMessageBox.information(self,self.t('Analys pågår','Analysis running'),self.t('Vänta tills analysen är färdig.','Wait until analysis completes.'));e.ignore()
        else:e.accept()

def tree_icon():
    pix=QPixmap(128,128);pix.fill(Qt.transparent);p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen);p.setBrush(QColor('#e1efda'));p.drawRoundedRect(2,2,124,124,25,25);p.setBrush(QColor('#79543b'));p.drawRect(57,65,14,44);p.setBrush(QColor('#39804b'))
    for x,y,w in [(39,14,50),(20,38,53),(56,38,53),(38,45,52)]:p.drawEllipse(x,y,w,w)
    p.setPen(QPen(QColor('#ef4444'),6));p.drawLine(55,49,73,67);p.drawLine(73,49,55,67);p.end();return QIcon(pix)

def main():
    app=QApplication(sys.argv);app.setApplicationName('TreeCount');app.setWindowIcon(tree_icon());w=Window();w.show()
    # CI smoke-tests the actual frozen executable, not just its unfrozen modules.
    # An external timeout prevents a blocking native error dialog hanging the build.
    if len(sys.argv)==3 and sys.argv[1]=='--smoke-test':
        image=Path(sys.argv[2])
        def smoke():
            try:
                if not w.load_image(str(image)) or native_resolution(str(image)) is None:
                    app.exit(1);return
                width,height=w.img.size
                w.area=((1,1),(width-1,1),(width-1,height-1),(1,height-1))
                w.rgb_policy.setCurrentIndex(w.rgb_policy.findData(REVIEW_POLICY))
                w.update_controls()
                w.rgb_action.trigger()
                if not w.busy:app.exit(2);return
                def check():
                    if w.busy:QTimer.singleShot(100,check)
                    else:app.exit(0 if w.last_settings and w.last_settings.get('mode')=='RGB' and w.export_button.isEnabled() else 3)
                QTimer.singleShot(100,check)
            except Exception:
                app.exit(4)
        QTimer.singleShot(0,smoke)
    return app.exec()

if __name__=='__main__':
    sys.exit(main())
