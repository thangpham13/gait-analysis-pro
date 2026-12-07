"""Tao cac file PDF de in (kich thuoc that, don vi mm). Chay: python tao_file_in.py"""
import math
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT = "Helvetica"
for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
    try:
        pdfmetrics.registerFont(TTFont("DV", p))
        FONT = "DV"
    except Exception:
        pass

COLORS = {"red": (0.85, 0.10, 0.10), "yellow": (0.98, 0.85, 0.05), "blue": (0.10, 0.25, 0.85)}


def scale_bars(c, x, y):
    """Thanh 100 mm ngang va doc de kiem tra may in co in dung 100% khong."""
    c.setLineWidth(0.5)
    c.setStrokeColorRGB(0, 0, 0)
    c.line(x * mm, y * mm, (x + 100) * mm, y * mm)
    for k in range(0, 101, 10):
        c.line((x + k) * mm, y * mm, (x + k) * mm, (y + (3 if k % 50 else 5)) * mm)
    c.line(x * mm, (y + 10) * mm, x * mm, (y + 110) * mm)
    for k in range(0, 101, 10):
        c.line(x * mm, (y + 10 + k) * mm, (x + (3 if k % 50 else 5)) * mm, (y + 10 + k) * mm)
    c.setFont(FONT, 7)
    c.drawString((x + 102) * mm, (y - 1) * mm, "100 mm")
    c.drawString((x + 2) * mm, (y + 112) * mm, "100 mm")


def angle_templates(path, filled):
    W, H = landscape(A3)
    c = canvas.Canvas(path, pagesize=(W, H))
    L, R = 110.0, 25.0          # do dai canh (mm), ban kinh marker (mm)
    K = (210.0, 148.5)          # vi tri goi: giua chieu cao A3 (mm, goc duoi-trai)
    for phi in [0, 15, 30, 45, 60, 75, 90, 120]:
        Hp = (K[0], K[1] + L)
        Ap = (K[0] + L * math.sin(math.radians(phi)), K[1] - L * math.cos(math.radians(phi)))
        c.setLineWidth(0.3)
        c.setStrokeColorRGB(0.6, 0.6, 0.6)
        c.line(Hp[0] * mm, Hp[1] * mm, K[0] * mm, K[1] * mm)
        c.line(K[0] * mm, K[1] * mm, Ap[0] * mm, Ap[1] * mm)
        for (px, py), col, name in [(Hp, "red", "HONG (do)"), (K, "yellow", "GOI (vang)"), (Ap, "blue", "CO CHAN (xanh)")]:
            if filled:
                c.setFillColorRGB(*COLORS[col])
                c.circle(px * mm, py * mm, R * mm, stroke=0, fill=1)
            c.setStrokeColorRGB(0, 0, 0)
            c.setLineWidth(0.4)
            c.circle(px * mm, py * mm, R * mm, stroke=1, fill=0)
            c.line((px - 3) * mm, py * mm, (px + 3) * mm, py * mm)
            c.line(px * mm, (py - 3) * mm, px * mm, (py + 3) * mm)
            c.setFillColorRGB(0, 0, 0)
            c.setFont(FONT, 8)
            c.drawString((px + R + 2) * mm, (py - 1) * mm, name)
        c.setFont(FONT, 22)
        c.drawString(20 * mm, (H / mm - 25) * mm, f"GOC GAP GOI = {phi} do")
        c.setFont(FONT, 9)
        c.drawString(20 * mm, (H / mm - 33) * mm,
                     f"(goc trong hong-goi-co chan = {180 - phi} do). Canh = {L:.0f} mm. Marker duong kinh {2 * R:.0f} mm.")
        c.drawString(20 * mm, (H / mm - 39) * mm,
                     "IN DUNG 100% / ACTUAL SIZE. Do 2 thanh 100 mm: ca hai phai dung 100 mm (+/- 0,5 mm).")
        if not filled:
            c.drawString(20 * mm, (H / mm - 45) * mm,
                         "Cat giay mau tron dung duong kinh vong tron, dan KHIT trong vong tron, ve dau + o tam.")
        scale_bars(c, 20, 15)
        c.showPage()
    c.save()


def checkerboard(path, pagesize, nx, ny, sq):
    W, H = landscape(pagesize)
    c = canvas.Canvas(path, pagesize=(W, H))
    bw, bh = nx * sq, ny * sq
    x0 = (W / mm - bw) / 2
    y0 = (H / mm - bh) / 2 + 5
    c.setFillColorRGB(0, 0, 0)
    for i in range(nx):
        for j in range(ny):
            if (i + j) % 2 == 0:
                c.rect((x0 + i * sq) * mm, (y0 + j * sq) * mm, sq * mm, sq * mm, stroke=0, fill=1)
    c.setFont(FONT, 8)
    c.drawString(10 * mm, 6 * mm,
                 f"Ban co {nx}x{ny} o vuong, canh {sq} mm -> --cols {nx - 1} --rows {ny - 1} --square_mm {sq}. "
                 "IN 100% / ACTUAL SIZE, do lai canh o bang thuoc truoc khi dung.")
    c.showPage()
    c.save()


def three_targets(path):
    W, H = A4
    c = canvas.Canvas(path, pagesize=A4)
    for k, name in enumerate(["TRAI", "GIUA", "PHAI"]):
        cx, cy = 105, 240 - k * 85
        c.setFillColorRGB(0, 0, 0)
        c.circle(cx * mm, cy * mm, 30 * mm, stroke=0, fill=1)
        c.setFillColorRGB(1, 1, 1)
        c.circle(cx * mm, cy * mm, 18 * mm, stroke=0, fill=1)
        c.setFillColorRGB(0, 0, 0)
        c.circle(cx * mm, cy * mm, 3 * mm, stroke=0, fill=1)
        c.setStrokeColorRGB(1, 1, 1)
        c.setLineWidth(0.6)
        c.line((cx - 30) * mm, cy * mm, (cx + 30) * mm, cy * mm)
        c.line(cx * mm, (cy - 30) * mm, cx * mm, (cy + 30) * mm)
        c.setFont(FONT, 14)
        c.drawString((cx + 34) * mm, cy * mm, name)
    c.setFont(FONT, 8)
    c.drawString(15 * mm, 10 * mm, "Cat 3 muc tieu, dan len thanh ngang tai DO CAO ONG KINH, cach deu D met (do bang thuoc day).")
    c.showPage()
    c.save()


if __name__ == "__main__":
    angle_templates("mau_goc_chuan_A3_in_mau.pdf", filled=True)
    angle_templates("mau_goc_chuan_A3_dan_giay_mau.pdf", filled=False)
    checkerboard("ban_co_A4_9x6.pdf", A4, 10, 7, 25)
    checkerboard("ban_co_A3_10x7.pdf", A3, 11, 8, 30)
    three_targets("muc_tieu_3_diem_A4.pdf")
    print("Da tao xong cac file PDF.")
