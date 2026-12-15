#!/usr/bin/env python3
"""Create a dimensioned, explicitly synthetic PTO apartment floor plan and schedule."""
from __future__ import annotations

import math
import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = ROOT / "output" / "pdf" / "pto-demo-floor-plans-and-room-schedule.pdf"
OUT_SVG_DIR = ROOT / "assets" / "demo"
OUT_MANIFEST = ROOT / "assets" / "demo" / "pto-demo-floor-plan-geometry.json"

FLOOR_DEPTH = 23800  # mm
FLAT_DEPTH = 10100
CORRIDOR_DEPTH = 3600
CORRIDOR_Y0 = FLAT_DEPTH
CORRIDOR_Y1 = CORRIDOR_Y0 + CORRIDOR_DEPTH
TOP_FLAT_Y0 = CORRIDOR_Y1
FLOOR_WIDTH = 42000
FLAT_X0 = 6000
FLAT_X1 = 36000
WEST_CORE = (0, 6000, 5900, 17900)
EAST_CORE = (37000, 42000, 5900, 17900)
MOP_BOTTOM = (0, 6000, 0, 4700)
MOP_TOP = (0, 6000, 18100, FLOOR_DEPTH)

UNITS = [
    ("01", 58.4), ("02", 64.2), ("03", 47.8), ("04", 72.1), ("05", 53.6),
    ("06", 68.3), ("07", 61.9), ("08", 45.7), ("09", 79.5), ("10", 56.0),
]
MOPS = [("11", "Помещение уборочного инвентаря / МОП", 28.2),
        ("12", "Общая кладовая / МОП", 34.5)]
AXIS_X = [0, 6000, 12000, 18000, 24000, 30000, 36000, 42000]
AXIS_Y = [0, 5950, 11900, 17850, 23800]
AXIS_Y_NAMES = ["А", "Б", "В", "Г", "Д"]

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if not os.path.exists(FONT_REGULAR):
    FONT_REGULAR = "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    FONT_BOLD = "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
pdfmetrics.registerFont(TTFont("PTO", FONT_REGULAR))
pdfmetrics.registerFont(TTFont("PTO-Bold", FONT_BOLD))

PAGE_W, PAGE_H = 594 * 2.83464567, 420 * 2.83464567  # A2 landscape, points
MM = 2.83464567


def rooms_for_unit(area: float):
    width = area / (FLAT_DEPTH / 1000)
    vals = [4.0, 2 * width - 4.0, 1.55 * width, 1.55 * width, 2.5 * width, 2.5 * width]
    vals[-1] += area - sum(vals)  # Keep the displayed schedule sum exact.
    return [
        ("Санузел", vals[0]), ("Прихожая", vals[1]), ("Кухня", vals[2]),
        ("Гостиная", vals[3]), ("Спальня 1", vals[4]), ("Спальня 2", vals[5]),
    ]


def m(v):
    return v * MM


def dim_text(c, x, y, txt, size=7.1):
    c.setFont("PTO", size)
    c.setFillColor(HexColor("#272727"))
    c.drawCentredString(x, y, txt)


def draw_dimension(c, x1, y1, x2, y2, text, text_offset=2.3, size=7.2):
    c.setStrokeColor(HexColor("#333333"))
    c.setLineWidth(0.35)
    c.line(x1, y1, x2, y2)
    angle = math.atan2(y2-y1, x2-x1)
    arrow = 2.0
    for x, y, a in ((x1, y1, angle), (x2, y2, angle + math.pi)):
        c.line(x, y, x + arrow*math.cos(a+0.45), y + arrow*math.sin(a+0.45))
        c.line(x, y, x + arrow*math.cos(a-0.45), y + arrow*math.sin(a-0.45))
    if abs(y2-y1) < 0.1:
        dim_text(c, (x1+x2)/2, y1 + text_offset*MM, text, size)
    else:
        c.saveState()
        c.translate(x1 - text_offset*MM, (y1+y2)/2)
        c.rotate(90)
        dim_text(c, 0, 0, text, size)
        c.restoreState()


def stroke_wall(c, x1, y1, x2, y2, weight=0.75, color="#191919"):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(weight)
    c.line(x1, y1, x2, y2)


def draw_window(c, x1, y1, x2, y2, direction):
    c.saveState()
    c.setStrokeColor(HexColor("#26435B"))
    c.setLineWidth(0.55)
    c.line(x1, y1, x2, y2)
    if direction in ("top", "bottom"):
        c.line(x1, y1 + (1.4*MM if direction == "top" else -1.4*MM), x2, y2 + (1.4*MM if direction == "top" else -1.4*MM))
        c.line(x1, y1 + (3.1*MM if direction == "top" else -3.1*MM), x2, y2 + (3.1*MM if direction == "top" else -3.1*MM))
    else:
        c.line(x1 + (1.4*MM if direction == "right" else -1.4*MM), y1, x2 + (1.4*MM if direction == "right" else -1.4*MM), y2)
        c.line(x1 + (3.1*MM if direction == "right" else -3.1*MM), y1, x2 + (3.1*MM if direction == "right" else -3.1*MM), y2)
    c.restoreState()


def draw_door(c, x, y, width, orientation="horizontal", inward=1, color="#202020"):
    """Door gap is already left in the wall; draw leaf and 90-degree swing arc."""
    c.saveState()
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(0.45)
    w = width * 1000 * (MM/100)  # width is in metres; drawing scale is 1:100
    if orientation == "horizontal":
        c.line(x, y, x, y + inward*w)
        c.arc(x - w, y - w if inward < 0 else y, x + w, y + w if inward > 0 else y, 0 if inward > 0 else 180, 90)
    else:
        c.line(x, y, x + inward*w, y)
        c.arc(x - w if inward < 0 else x, y - w, x + w if inward > 0 else x, y + w, 270 if inward > 0 else 90, 90)
    c.restoreState()


def unit_boxes():
    out=[]
    for i, (suf, area) in enumerate(UNITS):
        row = 0 if i < 5 else 1
        col = i if i < 5 else i - 5
        x = FLAT_X0 + sum(round(UNITS[j][1] * 1000 / (FLAT_DEPTH / 1000)) for j in range((0 if row == 0 else 5), (0 if row == 0 else 5)+col))
        w = round(area * 1000 / (FLAT_DEPTH / 1000))
        y = TOP_FLAT_Y0 if row == 0 else 0
        out.append({"id":f"03-{suf}","x":x,"y":y,"w":w,"h":FLAT_DEPTH,"area":area,"side":"top" if row==0 else "bottom"})
    return out


def draw_stair(c, x, y, w, h, label="ЛК"):
    c.setLineWidth(0.45)
    c.setStrokeColor(HexColor("#2A2A2A"))
    # Two flights and intermediate landing.
    pad=4*MM
    x0,y0=x+pad,y+pad
    sw=(w-2*pad)/2
    sh=(h-2*pad)/2
    c.rect(x0,y0,sw,sh,stroke=1,fill=0)
    c.rect(x0+sw,y0+sh,sw,sh,stroke=1,fill=0)
    for i in range(1,10):
        yy=y0+i*sh/10
        c.line(x0,yy,x0+sw,yy)
        xx=x0+sw+i*sw/10
        c.line(xx,y0+sh,xx,y0+sh+sh)
    c.line(x0+sw/2,y0+sh*0.15,x0+sw/2,y0+sh*0.85)
    c.line(x0+sw/2,y0+sh*0.85,x0+sw/2-2,y0+sh*0.75)
    c.line(x0+sw/2,y0+sh*0.85,x0+sw/2+2,y0+sh*0.75)
    c.setFont("PTO-Bold",7.4)
    c.drawCentredString(x+w/2,y+h+4*MM,label)


def draw_core(c, box, title, px, py):
    x0,x1,y0,y1=box
    scale=MM/100
    x,y,w,h=px(x0),py(y0), (x1-x0)*scale, (y1-y0)*scale
    # Core rooms and access lobby.
    c.setFillColor(HexColor("#F4F4F4")); c.rect(x,y,w,h,stroke=0,fill=1)
    c.setStrokeColor(HexColor("#252525")); c.setLineWidth(0.9); c.rect(x,y,w,h,stroke=1,fill=0)
    stair_w=min(w*0.58,w-12*MM)
    draw_stair(c,x+4*MM,y+4*MM,stair_w,h-8*MM)
    shaft_w=max(18*MM,w-stair_w-13*MM)
    shaft_x=x+stair_w+6*MM
    shaft_y=y+h/2-shaft_w/2
    c.rect(shaft_x,shaft_y,shaft_w,shaft_w,stroke=1,fill=0)
    c.setFont("PTO",6.5); c.drawCentredString(shaft_x+shaft_w/2,shaft_y+shaft_w/2-2,"ЛИФТ")
    c.setFont("PTO",6.0); c.drawCentredString(x+w/2,y+5*MM,title)


def draw_floor_plan(c, floor, page_no):
    ox,oy=m(73),m(91)
    scale=MM/100  # point conversion combined with 1:100 drawing scale
    def px(v): return ox+v*scale
    def py(v): return oy+v*scale
    c.setStrokeColor(HexColor("#1C1C1C")); c.setLineWidth(0.5)
    # Title and status note.
    c.setFillColor(HexColor("#182533")); c.setFont("PTO-Bold",16)
    c.drawString(m(18),PAGE_H-m(20),f"ПЛАН АРХИТЕКТУРНЫЙ · ЭТАЖ {floor}")
    c.setFillColor(HexColor("#526170")); c.setFont("PTO",8.2)
    c.drawString(m(18),PAGE_H-m(26),"Тестовый объект · Корпус 2 · Секция A · Планировочная схема, масштаб 1:100")
    # Axes, in fine gray lines.
    c.saveState(); c.setDash(4,2); c.setStrokeColor(HexColor("#9DA8B0")); c.setLineWidth(0.25)
    for xv in AXIS_X:
        c.line(px(xv),py(-950),px(xv),py(FLOOR_DEPTH+950))
    for yv in AXIS_Y:
        c.line(px(-950),py(yv),px(FLOOR_WIDTH+950),py(yv))
    c.restoreState()
    # Neutral room fills.
    c.setFillColor(HexColor("#F7F8F8")); c.rect(px(0),py(0),FLOOR_WIDTH*scale,FLOOR_DEPTH*scale,stroke=0,fill=1)
    c.setFillColor(HexColor("#F0F2F3")); c.rect(px(FLAT_X0),py(CORRIDOR_Y0),30000*scale,CORRIDOR_DEPTH*scale,stroke=0,fill=1)
    # Apartment outlines, internal partitions, entry doors, windows, and labels.
    for unit in unit_boxes():
        x0,y0,w,h=unit["x"],unit["y"],unit["w"],unit["h"]
        # Outer room rectangle.
        c.setFillColor(white); c.rect(px(x0),py(y0),w*scale,h*scale,stroke=0,fill=1)
        c.setStrokeColor(HexColor("#222222")); c.setLineWidth(0.62); c.rect(px(x0),py(y0),w*scale,h*scale,stroke=1,fill=0)
        mid=x0+w/2
        if unit["side"]=="bottom":
            y2=y0+m(2000); y3=y0+m(5100); y4=y0+m(5100); y5=y0+m(10100)
            # Bath wall, kitchen/living divider, bedroom divider.
            c.setLineWidth(0.42)
            c.line(px(x0+m(2000)),py(y0),px(x0+m(2000)),py(y0+m(2000)))
            c.line(px(x0),py(y0+m(2000)),px(x0+w),py(y0+m(2000)))
            c.line(px(x0),py(y0+m(5100)),px(x0+w),py(y0+m(5100)))
            c.line(px(mid),py(y0+m(2000)),px(mid),py(y0+m(10100)))
            # Front entrance gap / swing.
            door_x=px(x0+w/2); wall_y=py(y0+h)
            c.setFillColor(white); c.rect(door_x-900*scale,wall_y-0.35,900*scale,0.7,stroke=0,fill=1)
            draw_door(c,door_x,wall_y,0.9,"horizontal",inward=-1)
            # Windows on exterior south façade.
            draw_window(c,px(x0+w*0.22),py(y0),px(x0+w*0.44),py(y0),"bottom")
            draw_window(c,px(x0+w*0.56),py(y0),px(x0+w*0.78),py(y0),"bottom")
            cy=[y0+m(1000),y0+m(3550),y0+m(3550),y0+m(7600),y0+m(7600),y0+m(7600)]
        else:
            # Mirror room zones vertically; bathroom stays by the corridor-side entrance.
            c.setLineWidth(0.42)
            c.line(px(x0+m(2000)),py(y0+h),px(x0+m(2000)),py(y0+h-m(2000)))
            c.line(px(x0),py(y0+h-m(2000)),px(x0+w),py(y0+h-m(2000)))
            c.line(px(x0),py(y0+h-m(5100)),px(x0+w),py(y0+h-m(5100)))
            c.line(px(mid),py(y0),px(mid),py(y0+h-m(2000)))
            door_x=px(x0+w/2); wall_y=py(y0)
            c.setFillColor(white); c.rect(door_x-900*scale,wall_y-0.35,900*scale,0.7,stroke=0,fill=1)
            draw_door(c,door_x,wall_y,0.9,"horizontal",inward=1)
            draw_window(c,px(x0+w*0.22),py(y0+h),px(x0+w*0.44),py(y0+h),"top")
            draw_window(c,px(x0+w*0.56),py(y0+h),px(x0+w*0.78),py(y0+h),"top")
            cy=[y0+h-m(1000),y0+h-m(3550),y0+h-m(3550),y0+h-m(7600),y0+h-m(7600),y0+h-m(7600)]
        # Main apartment number tag.
        c.setFillColor(HexColor("#152A3A")); c.setFont("PTO-Bold",7.1)
        c.drawCentredString(px(x0+w/2),py(y0+h/2),f"{floor}-{unit['id'][-2:]}")
        # Room tags: function abbreviations are readable at 1:100.
        c.setFillColor(HexColor("#51616B")); c.setFont("PTO",5.8)
        c.drawCentredString(px(x0+1000),py(cy[0]),"С/У")
        c.drawCentredString(px(x0+w/2+1000),py(cy[1]),"ХОЛЛ")
        c.drawCentredString(px(x0+w/4),py(cy[2]),"КУХ.")
        c.drawCentredString(px(x0+3*w/4),py(cy[3]),"ГОСТ.")
        c.drawCentredString(px(x0+w/4),py(cy[4]),"СП.1")
        c.drawCentredString(px(x0+3*w/4),py(cy[5]),"СП.2")
    # Shared rooms and vertical circulation cores.
    for num, box, label in [(11,MOP_BOTTOM,"МОП / КЛАДОВАЯ"),(12,MOP_TOP,"МОП / ИНЖ. ПОМ." )]:
        x0,x1,y0,y1=box
        c.setFillColor(HexColor("#F5F5F5")); c.rect(px(x0),py(y0),(x1-x0)*scale,(y1-y0)*scale,stroke=0,fill=1)
        c.setStrokeColor(HexColor("#242424")); c.setLineWidth(0.65); c.rect(px(x0),py(y0),(x1-x0)*scale,(y1-y0)*scale,stroke=1,fill=0)
        c.setFillColor(HexColor("#152A3A")); c.setFont("PTO-Bold",7)
        c.drawCentredString(px((x0+x1)/2),py((y0+y1)/2+250),f"{floor}-{num:02d}")
        c.setFont("PTO",5.8); c.drawCentredString(px((x0+x1)/2),py((y0+y1)/2-300),label)
    draw_core(c,(0,6000,5900,17900),"ЛК / ЛИФТ",px,py)
    draw_core(c,(37000,42000,5900,17900),"ЛК / ЛИФТ",px,py)
    # Corridor walls and segmented access door openings.
    stroke_wall(c,px(6000),py(CORRIDOR_Y0),px(FLOOR_WIDTH-5000),py(CORRIDOR_Y0),0.75)
    stroke_wall(c,px(6000),py(CORRIDOR_Y1),px(FLOOR_WIDTH-6000),py(CORRIDOR_Y1),0.75)
    c.setFillColor(HexColor("#364653")); c.setFont("PTO-Bold",7.0)
    c.drawCentredString(px(21000),py(CORRIDOR_Y0+CORRIDOR_DEPTH/2),"КОРИДОР · ШИРИНА 3 600")
    c.setFont("PTO",6.2); c.drawCentredString(px(21000),py(CORRIDOR_Y0+CORRIDOR_DEPTH/2)-9,"Направление эвакуации →")
    # Columns at structural grid intersections; keep symbol pale so room geometry stays legible.
    c.setFillColor(HexColor("#D5D9DC"))
    for xv in AXIS_X:
        for yv in AXIS_Y:
            c.rect(px(xv)-200*scale,py(yv)-200*scale,400*scale,400*scale,stroke=0,fill=1)
    # Building envelope after openings and fills.
    c.setStrokeColor(HexColor("#171717")); c.setLineWidth(1.25)
    c.rect(px(0),py(0),FLOOR_WIDTH*scale,FLOOR_DEPTH*scale,stroke=1,fill=0)
    # Dimension chains: axes and total extents.
    for i,xv in enumerate(AXIS_X):
        c.setStrokeColor(HexColor("#252525")); c.setLineWidth(0.35)
        c.line(px(xv),py(-1800),px(xv),py(-400))
        c.circle(px(xv),py(-2400),m(2.3),stroke=1,fill=0)
        dim_text(c,px(xv),py(-2400)-2.2, str(i+1),6.5)
    for i in range(len(AXIS_X)-1):
        draw_dimension(c,px(AXIS_X[i]),py(-1800),px(AXIS_X[i+1]),py(-1800),f"{AXIS_X[i+1]-AXIS_X[i]:,}".replace(","," "),2.1,6.4)
    draw_dimension(c,px(0),py(-3600),px(FLOOR_WIDTH),py(-3600),"42 000",2.1,7)
    for i,(yv, lab) in enumerate(zip(AXIS_Y,AXIS_Y_NAMES)):
        c.setStrokeColor(HexColor("#252525")); c.setLineWidth(0.35)
        c.line(px(-900),py(yv),px(-400),py(yv))
        c.circle(px(-1550),py(yv),m(2.3),stroke=1,fill=0)
        dim_text(c,px(-1550),py(yv)-2.2,lab,6.5)
    for i in range(len(AXIS_Y)-1):
        xdim=px(-900-i*420)
        draw_dimension(c,xdim,py(AXIS_Y[i]),xdim,py(AXIS_Y[i+1]),f"{AXIS_Y[i+1]-AXIS_Y[i]:,}".replace(","," "),2.3,6.3)
    draw_dimension(c,px(-2800),py(0),px(-2800),py(FLOOR_DEPTH),"23 800",2.3,7)
    # North marker and scale bar.
    c.setFont("PTO-Bold",8); c.drawCentredString(px(FLOOR_WIDTH+1100),py(FLOOR_DEPTH-600),"СЕВЕР")
    c.setStrokeColor(HexColor("#222222")); c.setLineWidth(1.2)
    c.line(px(FLOOR_WIDTH+1100),py(FLOOR_DEPTH-1050),px(FLOOR_WIDTH+1100),py(FLOOR_DEPTH-180))
    c.line(px(FLOOR_WIDTH+1100),py(FLOOR_DEPTH-180),px(FLOOR_WIDTH+1100)-3,py(FLOOR_DEPTH-330))
    c.line(px(FLOOR_WIDTH+1100),py(FLOOR_DEPTH-180),px(FLOOR_WIDTH+1100)+3,py(FLOOR_DEPTH-330))
    # Legend and drawing assumptions.
    c.setFillColor(HexColor("#273847")); c.setFont("PTO-Bold",7.4)
    c.drawString(m(18),m(72),"УСЛОВНЫЕ ОБОЗНАЧЕНИЯ")
    c.setFillColor(HexColor("#3D4850")); c.setFont("PTO",6.4)
    c.drawString(m(18),m(67),"— несущие / наружные стены   ··· оси   ║ проём с окном   ↗ направление эвакуации")
    c.drawString(m(18),m(62),"Все размеры указаны в мм. Площадь экспликации рассчитана по принятой геометрии помещений, с округлением до 0,01 м².")
    c.drawString(m(18),m(57),"ТЕСТОВЫЙ ПРОЕКТНЫЙ ПЛАН. Геометрия и размеры приняты для демонстрации PTO и не подтверждены исходной проектной документацией.")
    # Title block.
    x0,y0=m(368),m(10); w,h=m(208),m(42)
    c.setStrokeColor(HexColor("#202020")); c.setLineWidth(0.65); c.rect(x0,y0,w,h,stroke=1,fill=0)
    c.line(x0,y0+m(25),x0+w,y0+m(25)); c.line(x0,y0+m(13),x0+w,y0+m(13))
    c.line(x0+m(141),y0,x0+m(141),y0+m(25)); c.line(x0+m(172),y0,x0+m(172),y0+m(25))
    c.setFillColor(HexColor("#1B2731")); c.setFont("PTO-Bold",8.0)
    c.drawString(x0+m(3),y0+m(34),"ПЛАН ЭТАЖА И ЭКСПЛИКАЦИЯ")
    c.setFont("PTO",6.4); c.drawString(x0+m(3),y0+m(28),"Тестовый объект · Корпус 2 · Секция A · Санкт-Петербург (условный адрес)")
    c.setFont("PTO-Bold",7.2); c.drawString(x0+m(3),y0+m(16),f"Архитектурный план · этаж {floor}")
    c.setFont("PTO",6.4); c.drawString(x0+m(3),y0+m(6),"Статус: ДЕМО · требует замены утверждённым планом")
    c.setFont("PTO",6.2); c.drawString(x0+m(144),y0+m(16),"М 1:100")
    c.drawString(x0+m(144),y0+m(6),"Лист")
    c.setFont("PTO-Bold",8); c.drawCentredString(x0+m(187),y0+m(12),f"{page_no}/6")
    c.setFont("PTO",5.5); c.drawCentredString(x0+m(187),y0+m(4),"15.12.2026")


def draw_schedule(c, floor, page_no):
    c.setFillColor(HexColor("#182533")); c.setFont("PTO-Bold",16)
    c.drawString(m(18),PAGE_H-m(20),f"ЭКСПЛИКАЦИЯ ПОМЕЩЕНИЙ · ЭТАЖ {floor}")
    c.setFillColor(HexColor("#526170")); c.setFont("PTO",8.2)
    c.drawString(m(18),PAGE_H-m(26),"Тестовый объект · Корпус 2 · Секция A · Состав помещений по демонстрационной планировке")
    # Column geometry.
    x0=m(18); top=PAGE_H-m(38); rowh=m(4.1)
    widths=[m(30),m(44),m(142),m(52),m(252)]
    xs=[x0]
    for wid in widths: xs.append(xs[-1]+wid)
    headers=["Поз.","Помещение","Наименование / назначение","Площадь, м²","Примечание"]
    c.setFillColor(HexColor("#E9EDF0")); c.rect(x0,top-rowh,xs[-1]-x0,rowh,stroke=0,fill=1)
    c.setStrokeColor(HexColor("#58636D")); c.setLineWidth(0.45)
    for x in xs: c.line(x,top,x,top-rowh)
    c.line(x0,top,xs[-1],top); c.line(x0,top-rowh,xs[-1],top-rowh)
    c.setFillColor(HexColor("#1D2A35")); c.setFont("PTO-Bold",7.5)
    for i,header in enumerate(headers): c.drawString(xs[i]+m(1.5),top-rowh+m(1.6),header)
    rows=[]
    for unit in UNITS:
        suf,area=unit
        rows.append((f"{floor}-{suf}","Квартира",f"Квартира {floor}-{suf} · общая площадь",area,"10 помещений; внутренний состав — ниже"))
        for j,(name,room_area) in enumerate(rooms_for_unit(area),1):
            rows.append((f"{floor}-{suf}.{j}","Внутреннее помещение",name,room_area,"В составе квартиры "+f"{floor}-{suf}"))
    for suf,name,area in MOPS:
        rows.append((f"{floor}-{suf}","МОП",name,area,"Общее помещение секции; доступ по роли"))
    y=top-rowh
    for i,row in enumerate(rows):
        y2=y-rowh
        if row[1]=="Квартира":
            c.setFillColor(HexColor("#F0F3F5")); c.rect(x0,y2,xs[-1]-x0,rowh,stroke=0,fill=1)
        c.setStrokeColor(HexColor("#9DA7AE")); c.setLineWidth(0.25)
        for x in xs: c.line(x,y,x,y2)
        c.line(x0,y2,xs[-1],y2)
        c.setFillColor(HexColor("#273440")); c.setFont("PTO-Bold" if row[1]=="Квартира" else "PTO",6.7)
        c.drawString(xs[0]+m(1.5),y2+m(1.25),row[0])
        c.setFont("PTO",6.4); c.drawString(xs[1]+m(1.5),y2+m(1.25),row[1])
        c.drawString(xs[2]+m(1.5),y2+m(1.25),row[2])
        c.setFont("PTO-Bold" if row[1]=="Квартира" or row[1]=="МОП" else "PTO",6.6)
        c.drawRightString(xs[4]-m(2),y2+m(1.25),f"{row[3]:.2f}")
        c.setFont("PTO",6.3); c.drawString(xs[4]+m(2),y2+m(1.25),row[4])
        y=y2
    # Footer totals.
    flats=sum(a for _,a in UNITS)
    total=flats+sum(a for _,_,a in MOPS)
    c.setFillColor(HexColor("#1D2A35")); c.setFont("PTO-Bold",8.0)
    c.drawString(m(18),m(53),f"Итого квартир: 10 · МОП: 2 · площадь квартир: {flats:.2f} м² · площадь МОП: {sum(a for _,_,a in MOPS):.2f} м² · всего по экспликации: {total:.2f} м²")
    c.setFillColor(HexColor("#56636D")); c.setFont("PTO",6.5)
    c.drawString(m(18),m(46),"Площади указаны по заданной геометрии модели; они не являются обмерными данными и требуют проверки проектировщиком перед применением на объекте.")
    c.setStrokeColor(HexColor("#202020")); c.setLineWidth(0.6); c.rect(m(18),m(10),m(558),m(25),stroke=1,fill=0)
    c.setFont("PTO-Bold",7.5); c.drawString(m(22),m(25),f"Экспликация помещений · этаж {floor}")
    c.setFont("PTO",6.3); c.drawString(m(22),m(17),"Демо-версия для прототипа PTO · геометрия принята условно · не для производства строительных работ")
    c.drawRightString(m(572),m(21),f"Лист {page_no}/6 · М 1:100 · 15.12.2026")


def svg_plan(floor="03"):
    W,H=860,500; ox,oy,sc=88,40,15.5
    def X(mm): return ox+mm/1000*sc
    def Y(mm): return H-oy-mm/1000*sc
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       '<rect width="100%" height="100%" fill="#ffffff"/>',
       '<style>text{font-family:Arial,sans-serif;fill:#1d2933}.axis{stroke:#aab4bb;stroke-width:.7;stroke-dasharray:6 4}.wall{stroke:#111;stroke-width:2.2;fill:#fff}.part{stroke:#343b40;stroke-width:1.1;fill:none}.thin{stroke:#56616a;stroke-width:.7;fill:none}.dim{stroke:#5a646b;stroke-width:.7;fill:none}.room{font-size:8px;text-anchor:middle}.unit{font-size:11px;font-weight:700;text-anchor:middle}.small{font-size:7px}.axislabel{font-size:10px;font-weight:700;text-anchor:middle;fill:#3f4d56}</style>']
    # Axes and bubbles.
    for i,xv in enumerate(AXIS_X):
        s.append(f'<line class="axis" x1="{X(xv)}" y1="{Y(-1000)}" x2="{X(xv)}" y2="{Y(FLOOR_DEPTH+1000)}"/>')
        s.append(f'<circle cx="{X(xv)}" cy="{Y(-1450)}" r="8" fill="white" stroke="#66727a" stroke-width=".7"/><text class="axislabel" x="{X(xv)}" y="{Y(-1450)+3}">{i+1}</text>')
    for yv,lab in zip(AXIS_Y,AXIS_Y_NAMES):
        s.append(f'<line class="axis" x1="{X(-1000)}" y1="{Y(yv)}" x2="{X(FLOOR_WIDTH+1000)}" y2="{Y(yv)}"/>')
        s.append(f'<circle cx="{X(-1450)}" cy="{Y(yv)}" r="8" fill="white" stroke="#66727a" stroke-width=".7"/><text class="axislabel" x="{X(-1450)}" y="{Y(yv)+3}">{lab}</text>')
    # Envelope and corridor.
    s.append(f'<rect x="{X(0)}" y="{Y(FLOOR_DEPTH)}" width="{FLOOR_WIDTH/1000*sc}" height="{FLOOR_DEPTH/1000*sc}" fill="#fff" stroke="#111" stroke-width="3"/>')
    s.append(f'<rect x="{X(6000)}" y="{Y(CORRIDOR_Y1)}" width="{(FLOOR_WIDTH-12000)/1000*sc}" height="{CORRIDOR_DEPTH/1000*sc}" fill="#f0f2f3" stroke="#444" stroke-width="1.2"/>')
    # Units and internal partitions.
    for unit in unit_boxes():
        x0,y0,w,h=unit["x"],unit["y"],unit["w"],unit["h"]
        x,y=X(x0),Y(y0+h); ww=w/1000*sc; hh=h/1000*sc
        s.append(f'<rect x="{x}" y="{y}" width="{ww}" height="{hh}" class="wall"/>')
        if unit["side"]=="bottom":
            lines=[(x0+2000,y0,x0+2000,y0+2000),(x0,y0+2000,x0+w,y0+2000),(x0,y0+5100,x0+w,y0+5100),(x0+w/2,y0+2000,x0+w/2,y0+h)]
            win_y=y0
            labelYs=[y0+1000,y0+3500,y0+3500,y0+3500,y0+7600,y0+7600]
            door_y=y0+h
        else:
            lines=[(x0+2000,y0+h,x0+2000,y0+h-2000),(x0,y0+h-2000,x0+w,y0+h-2000),(x0,y0+h-5100,x0+w,y0+h-5100),(x0+w/2,y0,x0+w/2,y0+h-2000)]
            win_y=y0+h
            labelYs=[y0+h-1000,y0+h-3500,y0+h-3500,y0+h-3500,y0+h-7600,y0+h-7600]
            door_y=y0
        for x1,y1,x2,y2 in lines:
            s.append(f'<line class="part" x1="{X(x1)}" y1="{Y(y1)}" x2="{X(x2)}" y2="{Y(y2)}"/>')
        # Windows, as two thin parallel strokes in the exterior wall.
        for a,b in ((.22,.44),(.56,.78)):
            xa,xb=x0+w*a,x0+w*b
            off=125 if unit["side"]=="top" else -125
            s.append(f'<line class="thin" x1="{X(xa)}" y1="{Y(win_y+off)}" x2="{X(xb)}" y2="{Y(win_y+off)}"/>')
            s.append(f'<line class="thin" x1="{X(xa)}" y1="{Y(win_y+2*off)}" x2="{X(xb)}" y2="{Y(win_y+2*off)}"/>')
        # Main entrance break and leaf.
        dx=x0+w/2
        s.append(f'<line x1="{X(dx)}" y1="{Y(door_y)}" x2="{X(dx)}" y2="{Y(door_y+(900 if unit["side"]=="top" else -900))}" stroke="#111" stroke-width="1"/>')
        label = unit["id"][-2:] if floor is None else floor+"-"+unit["id"][-2:]
        s.append(f'<text class="unit" x="{X(x0+w/2)}" y="{Y(y0+h/2)}">{label}</text>')
        for lab, cx, cy in zip(["С/У","Холл","Кух.","Гост.","Сп.1","Сп.2"],
                               [x0+1000,x0+w/2+1000,x0+w/4,x0+3*w/4,x0+w/4,x0+3*w/4],labelYs):
            s.append(f'<text class="room" x="{X(cx)}" y="{Y(cy)}">{escape(lab)}</text>')
        # Bounds for transparent clickable unit hotspot on the app screen.
        unit["screenBounds"]={"x":round(x),"y":round(y),"width":round(ww),"height":round(hh)}
    # Shared spaces.
    for num,box,label in [("11",MOP_BOTTOM,"МОП / КЛАДОВАЯ"),("12",MOP_TOP,"МОП / ИНЖ. ПОМ.")]:
        x0,x1,y0,y1=box
        s.append(f'<rect x="{X(x0)}" y="{Y(y1)}" width="{(x1-x0)/1000*sc}" height="{(y1-y0)/1000*sc}" class="wall"/>')
        s.append(f'<text class="unit" x="{X((x0+x1)/2)}" y="{Y((y0+y1)/2)}">{num}</text><text class="small" text-anchor="middle" x="{X((x0+x1)/2)}" y="{Y((y0+y1)/2)-10}">{escape(label)}</text>')
    # Lift/stair cores, stair runs and elevator boxes.
    for x0,x1,y0,y1 in [WEST_CORE,EAST_CORE]:
        s.append(f'<rect x="{X(x0)}" y="{Y(y1)}" width="{(x1-x0)/1000*sc}" height="{(y1-y0)/1000*sc}" fill="#f1f2f3" stroke="#111" stroke-width="2"/>')
        sw=(x1-x0)*.56; sx=x0+300; sy=y0+300; sh=y1-y0-600
        s.append(f'<rect x="{X(sx)}" y="{Y(sy+sh)}" width="{sw/1000*sc}" height="{sh/1000*sc}" fill="none" stroke="#454f57" stroke-width=".9"/>')
        for i in range(1,10):
            yy=sy+i*sh/10
            s.append(f'<line class="thin" x1="{X(sx)}" y1="{Y(yy)}" x2="{X(sx+sw)}" y2="{Y(yy)}"/>')
        liftx=x0+(x1-x0)*.68; lifty=(y0+y1)/2-850
        s.append(f'<rect x="{X(liftx)}" y="{Y(lifty+1700)}" width="{(x1-liftx-250)/1000*sc}" height="1700/1000*{sc}" fill="none" stroke="#333" stroke-width=".9"/><text class="small" text-anchor="middle" x="{X(liftx+((x1-liftx-250)/2))}" y="{Y(lifty+850)}">ЛИФТ</text>')
        s.append(f'<text class="small" text-anchor="middle" x="{X((x0+x1)/2)}" y="{Y(y0+300)}">ЛК</text>')
    # Corridor label.
    s.append(f'<text class="unit" x="{X(21000)}" y="{Y(11900)}">КОРИДОР · 3 600 мм</text>')
    # Dimension strings: simplified dimension line and end witness marks.
    for ydim,label in [(-1800,"42 000 мм")]:
        s.append(f'<line class="dim" x1="{X(0)}" y1="{Y(ydim)}" x2="{X(FLOOR_WIDTH)}" y2="{Y(ydim)}"/><text class="small" text-anchor="middle" x="{X(FLOOR_WIDTH/2)}" y="{Y(ydim)-4}">{label}</text>')
    s.append(f'<line class="dim" x1="{X(-1800)}" y1="{Y(0)}" x2="{X(-1800)}" y2="{Y(FLOOR_DEPTH)}"/><text class="small" text-anchor="middle" transform="rotate(-90 {X(-1900)} {Y(FLOOR_DEPTH/2)})" x="{X(-1900)}" y="{Y(FLOOR_DEPTH/2)}">23 800 мм</text>')
    floor_title = "ТИПОВОЙ ЭТАЖ" if floor is None else "ЭТАЖ "+floor
    s.append(f'<text x="18" y="20" font-size="13" font-weight="700">ПЛАН АРХИТЕКТУРНЫЙ · СЕКЦИЯ А · {floor_title} · М 1:100</text>')
    s.append('<text x="18" y="485" font-size="8" fill="#64717a">Демо-план с принятыми размерами · оси и помещения выделены · не является рабочей документацией</text>')
    s.append('</svg>')
    return "\n".join(s)


def write_pdf():
    OUT_PDF.parent.mkdir(parents=True,exist_ok=True)
    c=canvas.Canvas(str(OUT_PDF),pagesize=(PAGE_W,PAGE_H),pageCompression=1)
    c.setTitle("PTO — демонстрационные планы этажей и экспликация")
    c.setAuthor("PTO · тестовый объект")
    for i,floor in enumerate(("03","04","05"),1):
        draw_floor_plan(c,floor,i)
        c.showPage()
    for i,floor in enumerate(("03","04","05"),4):
        draw_schedule(c,floor,i)
        c.showPage()
    c.save()
    OUT_SVG_DIR.mkdir(parents=True,exist_ok=True)
    for floor in ("03","04","05"):
        (OUT_SVG_DIR/f"pto-demo-floor-{floor}-plan.svg").write_text(svg_plan(floor),encoding="utf-8")
    (OUT_SVG_DIR/"pto-demo-floor-plan-interactive.svg").write_text(svg_plan(None),encoding="utf-8")
    # Geometry manifest keeps product hotspots tied to the same dimensions.
    import json
    units=unit_boxes()
    # SVG coordinates are local to image; provide normalized rectangles for clickable room targets.
    svg_ox,svg_oy,svg_sc=88,40,15.5
    for u in units:
        u["svgBounds"]={"x":round(svg_ox+u["x"]/1000*svg_sc,2),"y":round(500-svg_oy-(u["y"]+u["h"])/1000*svg_sc,2),"width":round(u["w"]/1000*svg_sc,2),"height":round(u["h"]/1000*svg_sc,2)}
    mops=[]
    for suf,box,area in [("11",MOP_BOTTOM,28.2),("12",MOP_TOP,34.5)]:
        x0,x1,y0,y1=box
        mops.append({"id":"03-"+suf,"x":x0,"y":y0,"w":x1-x0,"h":y1-y0,"area":area,"svgBounds":{"x":round(svg_ox+x0/1000*svg_sc,2),"y":round(500-svg_oy-y1/1000*svg_sc,2),"width":round((x1-x0)/1000*svg_sc,2),"height":round((y1-y0)/1000*svg_sc,2)}})
    manifest={"object":"Демо-объект · Корпус 2 · Секция A","scale":100,"units":"mm","floor":{"width":FLOOR_WIDTH,"depth":FLOOR_DEPTH,"corridorWidth":CORRIDOR_DEPTH,"floorDepth":FLAT_DEPTH,"axes":{"x":AXIS_X,"y":AXIS_Y,"xLabels":[str(i) for i in range(1,9)],"yLabels":AXIS_Y_NAMES}},"rooms":units+mops,"assumption":"All dimensions are synthetic design assumptions for the PTO prototype and are not verified by a licensed project source."}
    OUT_MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__ == "__main__":
    write_pdf()
    print(f"PDF: {OUT_PDF}")
    print(f"SVGs: {OUT_SVG_DIR}")
    print(f"Geometry: {OUT_MANIFEST}")
