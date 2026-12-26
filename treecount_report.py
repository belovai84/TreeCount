"""Two-page bilingual printable report, independent of Qt."""
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from xml.sax.saxutils import escape
from math import floor, ceil, isfinite
from treecount_engine import TREE, counts

DARK='#18392e'; GREEN='#337b51'; LIGHT='#eaf2ed'; MUTED='#53675e'; BLACK='#182820'
def histogram(heights):
    if not heights:return []
    start=max(0,5*floor(min(heights)/5));end=max(start+5,5*(floor(max(heights)/5)+1))
    step=max(5,5*ceil((end-start)/60))
    bins=[0]*max(1,ceil((end-start)/step))
    for h in heights:bins[min(len(bins)-1,max(0,int((h-start)//step)))]+=1
    return [(start+i*step,start+(i+1)*step,n) for i,n in enumerate(bins)]

def write_report(path,image,points,metrics,scoped,name,day,source,settings,manual,lang='sv',yellow=True,blue=False,crowns=True,boxes=False,focused=False,rgb_cores=False):
    tr=lambda sv,en: en if lang=='en' else sv
    r,y,b=counts(points);red=[p for p in points if p.kind==TREE]
    heights=[p.height_m for p in red if p.height_m is not None and isfinite(p.height_m) and p.height_m>=0]
    areas=[p.area_m2 for p in red if p.area_m2 is not None and isfinite(p.area_m2) and p.area_m2>=0]
    m=metrics; c=canvas.Canvas(str(path),pagesize=A4);W,H=A4;left=42;right=W-42;ww=right-left
    c.setTitle('TreeCount — '+str(name));c.setAuthor('TreeCount')
    def fill(hex_):c.setFillColor(colors.HexColor(hex_))
    def txt(x,y,text,size=10,bold=False,color=BLACK):
        fill(color);c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawString(x,y,str(text))
    def para(text,x,top,width,size=10,color=BLACK,maxh=None):
        style=ParagraphStyle('p',fontName='Helvetica',fontSize=size,leading=size*1.35,textColor=colors.HexColor(color),splitLongWords=True)
        p=Paragraph(escape(str(text)),style);_,h=p.wrap(width,1000)
        if maxh and h>maxh:
            # Reduce font for exceptionally long file names/settings.
            return para(text,x,top,width,max(7,size-1),color,None) if size>7 else top
        p.drawOn(c,x,top-h);return top-h
    def header(page,title):
        fill(DARK);c.rect(0,H-92,W,92,stroke=0,fill=1)
        fill('#d7e9d8');c.roundRect(left,H-66,38,38,8,stroke=0,fill=1)
        fill('#805c43');c.rect(left+17,H-61,4,12,stroke=0,fill=1)
        fill(GREEN)
        for dx,dy,rad in ((19,49,10),(12,44,8),(26,44,8)):
            c.circle(left+dx,H-dy,rad,stroke=0,fill=1)
        c.setStrokeColor(colors.HexColor('#e84a45'));c.setLineWidth(1.7)
        c.line(left+15,H-45,left+23,H-53);c.line(left+15,H-53,left+23,H-45)
        txt(left+50,H-40,'TreeCount v0.10.3',12,True,'#e1f1e4');txt(left+50,H-64,title,21,True,'#ffffff')
        c.setStrokeColor(colors.HexColor('#dae4dd'));c.line(left,43,right,43)
        txt(left,29,'TreeCount  |  '+str(day),8,False,MUTED)
        fill(MUTED);c.setFont('Helvetica',8);c.drawRightString(right,29,f'{page} / 2')
    def tile(x,top,w,label,value):
        fill(LIGHT);c.roundRect(x,top-52,w,52,7,stroke=0,fill=1)
        para(label,x+10,top-8,w-20,8,MUTED);txt(x+10,top-39,value,18,True,DARK)
    def val(v,fmt):return fmt.format(v) if v is not None else '–'
    header(1,tr('Trädinventering','Tree inventory'))
    top=H-110
    top=para(name,left,top,ww,18,DARK,48)-7
    top=para(tr('Inventeringsdatum: ','Inventory date: ')+day+'  |  '+tr('Källa: ','Source: ')+source,left,top,ww,9,MUTED,35)-7
    scope=tr('Avgränsad inventeringsyta','Selected inventory area') if scoped else tr('Hela bilden (ingen areal avgränsad)','Full image (no inventory boundary)')
    txt(left,top-10,scope,10,True,GREEN);top-=21
    gap=8;tw=(ww-2*gap)/3
    entries=[(tr('Sannolika träd','Likely trees'),str(r)),(tr('Osäkra kandidater','Review candidates'),f'{y} ({100*y/(r+y):.1f} %)' if r+y else str(y)),(tr('Medelhöjd','Mean height'),val(sum(heights)/len(heights) if heights else None,'{:.1f} m')),
       (tr('Inventeringsyta','Inventory area'),val(m.area_m2/10000 if m.area_m2 is not None else None,'{:.3f} ha')),(tr('Sannolika träd per hektar','Likely trees per hectare'),val(m.density,'{:.1f}')),(tr('Karterad krontäckning','Mapped canopy cover'),val(m.canopy_pct,'{:.1f} %'))]
    for i,(label,value) in enumerate(entries):tile(left+(i%3)*(tw+gap),top-(i//3)*60,tw,label,value)
    top-=127
    missing=[]
    if not heights:missing.append(tr('Medelhöjd: höjddata saknas.','Mean height: no height data.'))
    if m.density is None:
        if m.reason=='review_only':missing.append(tr('Träd/ha: endast osäkra kandidater.','Trees/ha: review candidates only.'))
        elif m.reason=='low_coverage':missing.append(tr('Träd/ha: datatäckning under 98 %.','Trees/ha: data coverage below 98%.'))
        else:missing.append(tr('Träd/ha: arealdata saknas eller räcker inte.','Trees/ha: area data missing or insufficient.'))
    if m.canopy_pct is None:
        missing.append(tr('Krontäckning: fullständiga kronkonturer saknas.','Canopy cover: full crown outlines unavailable.') if rgb_cores else tr('Krontäckning: underlag saknas eller räcker inte.','Canopy cover: data missing or insufficient.'))
    if missing:top=para(' '.join(missing),left,top,ww,8,MUTED)-9
    # Legend reflects the actual export visibility. Red is always present.
    keys=[('#ff3030',tr('Sannolika träd','Likely trees'))]
    if yellow:keys.append(('#ffcf32',tr('Osäkra','Review')))
    if blue:keys.append(('#3b82ff',tr('Byggnadskandidater','Roof candidates')))
    if scoped:keys.append(('#42bdb8',tr('Inventeringsyta','Inventory area')))
    x=left
    for color,label in keys:
        fill(color);c.rect(x,top-9,8,8,stroke=0,fill=1);txt(x+12,top-8,label,8);x+=c.stringWidth(label,'Helvetica',8)+38
    top-=20
    # The entire map fits on page 1, regardless of aspect ratio.
    f=min(ww/image.width,(top-66)/image.height)
    iw,ih=image.width*f,image.height*f
    c.drawImage(ImageReader(image),left+(ww-iw)/2,top-ih,iw,ih,mask='auto')
    para(tr('Röda kryss räknas. Konturer är uppskattningar. Felmarginal: ej kalibrerad.',
             'Red crosses are counted. Outlines are estimates. Error margin: not calibrated.'),left,top-ih-8,ww,8,MUTED)
    c.showPage()
    header(2,tr('Analys och höjder','Analysis and heights'));top=H-117
    txt(left,top,tr('Höjdfördelning','Height distribution'),15,True,DARK);top-=17
    top=para(tr(f'{len(heights)} av {r} sannolika träd har höjddata. Höjdklassernas övre gräns ingår inte.',
               f'{len(heights)} of {r} likely trees have height data. Upper bin limits are exclusive.'),left,top,ww,9,MUTED)-7
    bins=histogram(heights);chart_h=176;bottom=top-chart_h
    if bins:
        cx=left+35;cw=ww-42;maxn=max(n for _,_,n in bins);plot_h=chart_h-34;step=max(1,ceil(maxn/4));limit=step*ceil(maxn/step)
        for n in range(0,limit+1,step):
            yy=bottom+24+plot_h*n/limit;c.setStrokeColor(colors.HexColor('#dce6df'));c.setLineWidth(.5);c.line(cx,yy,cx+cw,yy);txt(left,yy-3,str(n),8,False,MUTED)
        bw=cw/len(bins)
        for i,(a,b_,n) in enumerate(bins):
            x=cx+bw*i;bh=plot_h*n/limit
            fill(GREEN);c.rect(x+bw*.12,bottom+24,bw*.76,bh,fill=1,stroke=0)
            if n:txt(x+bw*.12,bottom+27+bh,str(n),8,True,DARK)
            txt(x+bw*.1,bottom+10,f'{a:g}–{b_:g}',8,False,MUTED)
        txt(cx,bottom-3,tr('Höjd (m)','Height (m)'),8,False,MUTED)
    else:
        fill(LIGHT);c.roundRect(left,bottom+22,ww,chart_h-30,7,fill=1,stroke=0)
        txt(left+16,bottom+chart_h/2,tr('Höjddata saknas.','No height measurements available.'),12,False,MUTED)
    top=bottom-19
    rows=[
      (tr('Höjdspann','Height range'),f'{min(heights):.1f}–{max(heights):.1f} m' if heights else '–'),
      (tr('Summerad kronyta (ej klippt)','Summed crown area (not clipped)'),f'{sum(areas):.0f} m² ({len(areas)}/{r})' if areas else '–'),
      (tr('Uteslutna byggnadskandidater','Excluded roof candidates'),str(b)),
      (tr('Datatäckning i inventeringsytan','Data coverage in selected area'),val(m.valid_pct,'{:.1f} %')),
      (tr('Manuella ändringar (valt område)','Manual edits (selected area)') if focused else tr('Manuella ändringar (hela bilden)','Manual edits (full image)'),str(manual))]
    for i,(key,va) in enumerate(rows):
        if i%2==0:fill(LIGHT);c.rect(left,top-19,ww,20,fill=1,stroke=0)
        txt(left+7,top-12,key,9);fill(DARK);c.setFont('Helvetica-Bold',9);c.drawRightString(right-7,top-12,va);top-=20
    top-=12;txt(left,top,tr('Metod och begränsningar','Method and limitations'),13,True,DARK);top-=10
    top=para(settings,left,top,ww,9,BLACK,77)-7
    notes=tr(
      'Felmarginal: ej kalibrerad. Träd räknas efter kryssens position inom gränsen. Karterad krontäckning är den sammanlagda ytan av röda kronkonturer inom området utan dubbelräkning, även delar av kronor vars kryss ligger utanför. Träd utan konturer bidrar inte till täckningen. Analysen görs på hela bilden. Arealbaserade nyckeltal kräver en metrisk projektion och minst 98 % uppskattad datatäckning. Höjder kan vara fel där marknivån är uppskattad. Blå objekt kan vara felklassificerade.',
      'Error margin: not calibrated. Trees are counted by the position of their crosses within the boundary. Mapped canopy cover is the union of red crown outlines clipped to the area, including portions of crowns whose crosses lie outside. Trees without outlines do not contribute. The analysis runs on the full image. Area-based indicators require a metric projection and at least 98% estimated data coverage. Heights may be inaccurate where ground is estimated. Blue objects may be misclassified.')
    if rgb_cores:
        notes=notes.replace(tr('Karterad krontäckning är den sammanlagda ytan av röda kronkonturer inom området utan dubbelräkning, även delar av kronor vars kryss ligger utanför. Träd utan konturer bidrar inte till täckningen.','Mapped canopy cover is the union of red crown outlines clipped to the area, including portions of crowns whose crosses lie outside. Trees without outlines do not contribute.'),tr('Bildbaserade konturer är delvisa kronkärnor, inte hela kronytor. Krontäckning och kronyta beräknas inte från dessa kärnor.','Image-based outlines are partial crown cores, not full canopy boundaries. Canopy cover and crown area are not calculated from these cores.'))
    if focused:
        notes=notes.replace(tr('Analysen görs på hela bilden.','The analysis runs on the full image.'),tr('Valt område analyseras med marginal. Gula fynd kräver granskning.','The selected area is analysed with a buffer. Yellow finds require review.'))
    if m.sample_m is not None:notes+=tr(f' Beräknad rutstorlek ≈ {m.sample_m:.2f} m.',f' Approximate sample grid ≈ {m.sample_m:.2f} m.')
    if m.reason=='review_only':notes+=tr(' Träd/ha visas inte när endast osäkra kandidater finns.',' Trees/ha is not reported when all candidates need review.')
    if m.reason in ('low_coverage','coverage_error','no_geo'):notes+=tr(' Arealbaserade nyckeltal kunde inte beräknas för denna avgränsning.',' Area-based indicators could not be calculated for this boundary.')
    para(notes,left,top,ww,8,MUTED)
    c.showPage();c.save()
