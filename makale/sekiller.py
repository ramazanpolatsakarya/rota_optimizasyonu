"""Makale şekilleri: akış şemaları, çalışma alanı ve optimum rota haritaları, tüm (s, t) çiftlerinin dağılımı.

Kullanım (proje kökünden):
    python makale/sekiller.py --cikti "../Ön Çalışma-2 şekiller"

Şekil 3 (yazılım arayüzü) ayrı üretilir: makale/ekran_goruntusu.py.
Harita altlığı OpenStreetMap karolarıdır; karolar makale/.onbellek klasöründe saklanır.
Optimum rotanın yol geometrisi makale/optimum_rota.json dosyasından okunur; dosya yoksa ya da
ziyaret sırası değiştiyse OSRM'den yeniden alınır (OSRM verisi zamanla güncellendiği için saklanır).
"""
import argparse
import io
import json
import math
import os
import sys
import time
import urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
import numpy as np
import pandas as pd
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
from base import osrm  # noqa: E402

ROUTE_CACHE = os.path.join(HERE, "optimum_rota.json")
TILE_CACHE = os.path.join(HERE, ".onbellek")
OUT = os.path.join(HERE, "cikti", "sekiller")

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1 = "#257de0"                       # kategorik 1 (rota)
# Yazı tipi makale metniyle aynı (Times New Roman). Şekiller belgedeki basılı genişlikleriyle çizilir
# (tam genişlik 16 cm, Şekil 5 9 cm); böylece buradaki punto değerleri basılı sayfadaki gerçek büyüklüktür.
FONT = "Times New Roman"
plt.rcParams.update({"font.family": FONT, "font.size": 9, "text.color": INK,
                     "axes.edgecolor": AXIS, "mathtext.fontset": "custom", "mathtext.rm": FONT,
                     "mathtext.it": f"{FONT}:italic", "mathtext.bf": f"{FONT}:bold", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2})
CM = 1 / 2.54
DPI = 300
FULL_W = 16.0  # cm; A4, 2,5 cm kenar boşluklu metin genişliği (belge.js TEXT_W)


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    print("şekil:", path)


# ---------------------------------------------------------------- akış şemaları
FLOW_FS, FLOW_LABEL_FS, FLOW_TITLE_FS = 8.5, 8, 9.5
BOX_W, BOX_H = 5.4, 0.95          # işlem kutusu (veri birimi; 1 birim ≈ 0,96 cm)
TERM_H = BOX_H / 1.3              # başla/dur kutusunun yüksekliği


def node(ax, x, y, text, kind="proc", w=BOX_W, h=BOX_H):
    if kind == "term":
        ax.add_patch(FancyBboxPatch((x - w / 4, y - TERM_H / 2), w / 2, TERM_H,
                                    boxstyle=f"round,pad=0,rounding_size={TERM_H / 2}",
                                    fc="white", ec=INK, lw=0.8))
    elif kind == "dec":
        ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)],
                             closed=True, fc="white", ec=INK, lw=0.8))
    else:
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="white", ec=INK, lw=0.8))
    ax.text(x, y, text, ha="center", va="center", fontsize=FLOW_FS, linespacing=1.2)


def arrow(ax, pts, label=None, label_at=0, label_offset=(0.12, 0.12), ha="left"):
    pts = np.array(pts, dtype=float)
    if len(pts) > 2:
        ax.plot(pts[:-1, 0], pts[:-1, 1], color=INK, lw=0.8, solid_capstyle="butt")
    ax.annotate("", xy=pts[-1], xytext=pts[-2],
                arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", lw=0.8, color=INK,
                                shrinkA=0, shrinkB=0))
    if label:
        p = pts[label_at]
        ax.text(p[0] + label_offset[0], p[1] + label_offset[1], label, fontsize=FLOW_LABEL_FS, color=INK2,
                ha=ha, va="bottom")


def flow_axes(ax, height, title, ymin=1.2):
    ax.set_xlim(0, 8); ax.set_ylim(ymin, height); ax.set_aspect("equal"); ax.axis("off")
    ax.text(0.1, height - 0.2, title, fontsize=FLOW_TITLE_FS, fontweight="bold", va="top")


def flowcharts():
    H, YMIN = 17.2, 1.2   # (b)'deki "Dur" kutusunun altı YMIN'e yakın
    fig, (a, b) = plt.subplots(1, 2, figsize=(FULL_W * CM, FULL_W * CM * (H - YMIN) / 16.4))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01, wspace=0.04)
    x, w, h, th = 4.0, BOX_W, BOX_H, TERM_H / 2
    below = lambda yy, hh: yy - hh / 2   # kutunun alt kenarı
    above = lambda yy, hh: yy + hh / 2   # kutunun üst kenarı

    # (a) Genetik algoritma (hibrit: her yeni rotaya 2-opt)
    flow_axes(a, H, "(a) Genetik algoritma")
    y = dict(start=16.0, init=14.75, sel=13.3, cross=11.85, dec1=10.3, mut=8.75, keep=7.3, dec2=5.8, best=4.3, end=3.1)
    DW, DH = 3.4, 1.25   # karar kutuları
    node(a, x, y["start"], "Başla", "term")
    node(a, x, y["init"], "Başlangıç popülasyonu: P rastgele rota\n(her rotaya 2-opt, uzunluğa göre sırala)")
    node(a, x, y["sel"], "Sıralamaya dayalı seçimle\n2λ ebeveyn seç")
    node(a, x, y["cross"], "Sıradaki ebeveyn çiftinden çaprazlama\nile çocuk rota üret, 2-opt uygula")
    node(a, x, y["dec1"], "λ çocuk\nüretildi mi?", "dec", DW, DH)
    node(a, x, y["mut"], "$p_m$ olasılıkla rastgele bir rotaya\naraya ekleme mutasyonu (+2-opt)")
    node(a, x, y["keep"], "Popülasyonda olmayan rotaları ekle;\nen kısa P rotayı koru (elitizm)")
    node(a, x, y["dec2"], "G nesle\nulaşıldı mı?", "dec", DW, DH)
    node(a, x, y["best"], "En kısa rotayı döndür")
    node(a, x, y["end"], "Dur", "term")
    arrow(a, [(x, y["start"] - th), (x, above(y["init"], h))])
    for s, t in [("init", "sel"), ("sel", "cross")]:
        arrow(a, [(x, below(y[s], h)), (x, above(y[t], h))])
    arrow(a, [(x, below(y["cross"], h)), (x, above(y["dec1"], DH))])
    arrow(a, [(x, below(y["dec1"], DH)), (x, above(y["mut"], h))], "Evet", 0, (0.1, -0.33))
    lx = x - w / 2 - 0.35   # sol döngü: λ çocuk tamamlanmadıysa çaprazlamaya dön
    arrow(a, [(x - DW / 2, y["dec1"]), (lx, y["dec1"]), (lx, y["cross"]), (x - w / 2, y["cross"])],
          "Hayır", 0, (-0.1, 0.05), ha="right")
    arrow(a, [(x, below(y["mut"], h)), (x, above(y["keep"], h))])
    arrow(a, [(x, below(y["keep"], h)), (x, above(y["dec2"], DH))])
    arrow(a, [(x, below(y["dec2"], DH)), (x, above(y["best"], h))], "Evet", 0, (0.1, -0.33))
    rx = x + w / 2 + 0.45   # sağ döngü: yeni nesil
    arrow(a, [(x + DW / 2, y["dec2"]), (rx, y["dec2"]), (rx, y["sel"]), (x + w / 2, y["sel"])],
          "Hayır", 0, (0.1, 0.05))
    arrow(a, [(x, below(y["best"], h)), (x, y["end"] + th)])

    # (b) Benzetilmiş tavlama
    flow_axes(b, H, "(b) Benzetilmiş tavlama")
    y = dict(start=16.0, init=14.8, nb=13.4, d1=11.95, d2=10.3, acc=8.75, d3=7.2, cool=5.7, d4=4.3,
             best=2.95, end=1.75)
    D1, D2, D3, D4 = (3.0, 1.0), (4.6, 1.45), (4.6, 1.4), (3.0, 1.0)
    node(b, x, y["start"], "Başla", "term")
    node(b, x, y["init"], "Rastgele başlangıç rotası s\n$T \\leftarrow T_0$,  s* ← s")
    node(b, x, y["nb"], "Komşu rota s′: rastgele bir parçayı\nters çevir;  ΔC = C(s′) − C(s)")
    node(b, x, y["d1"], "ΔC < 0 ?", "dec", *D1)
    node(b, x, y["d2"], "exp(−ΔC / T) > R ?\nR ~ U(0, 1)", "dec", *D2)
    node(b, x, y["acc"], "s ← s′\nC(s) < C(s*) ise s* ← s")
    node(b, x, y["d3"], "Bu sıcaklıkta\nL deneme bitti mi?", "dec", *D3)
    node(b, x, y["cool"], "T ← α · T")
    node(b, x, y["d4"], "$T \\leq T_{\\min}$ ?", "dec", *D4)
    node(b, x, y["best"], "En iyi rota s*'ı döndür")
    node(b, x, y["end"], "Dur", "term")
    arrow(b, [(x, y["start"] - th), (x, above(y["init"], h))])
    arrow(b, [(x, below(y["init"], h)), (x, above(y["nb"], h))])
    arrow(b, [(x, below(y["nb"], h)), (x, above(y["d1"], D1[1]))])
    arrow(b, [(x, below(y["d1"], D1[1])), (x, above(y["d2"], D2[1]))], "Hayır", 0, (0.1, -0.33))
    l1 = x - w / 2 - 0.25   # ΔC<0: doğrudan kabul
    arrow(b, [(x - D1[0] / 2, y["d1"]), (l1, y["d1"]), (l1, y["acc"]), (x - w / 2, y["acc"])], "Evet", 0,
          (-0.1, 0.05), ha="right")
    arrow(b, [(x, below(y["d2"], D2[1])), (x, above(y["acc"], h))], "Evet", 0, (0.1, -0.33))
    r1 = x + w / 2 + 0.25   # kabul edilmezse doğrudan L kontrolüne
    arrow(b, [(x + D2[0] / 2, y["d2"]), (r1, y["d2"]), (r1, y["d3"]), (x + D3[0] / 2, y["d3"])], "Hayır", 1,
          (-0.08, -0.45), ha="right")
    arrow(b, [(x, below(y["acc"], h)), (x, above(y["d3"], D3[1]))])
    arrow(b, [(x, below(y["d3"], D3[1])), (x, above(y["cool"], h))], "Evet", 0, (0.1, -0.33))
    l2 = x - w / 2 - 0.6    # aynı sıcaklıkta yeni komşu
    arrow(b, [(x - D3[0] / 2, y["d3"]), (l2, y["d3"]), (l2, y["nb"]), (x - w / 2, y["nb"])], "Hayır", 0,
          (-0.1, 0.05), ha="right")
    arrow(b, [(x, below(y["cool"], h)), (x, above(y["d4"], D4[1]))])
    r2 = x + w / 2 + 0.6    # soğumaya devam
    arrow(b, [(x + D4[0] / 2, y["d4"]), (r2, y["d4"]), (r2, y["nb"]), (x + w / 2, y["nb"])], "Hayır", 0,
          (0.1, 0.05))
    arrow(b, [(x, below(y["d4"], D4[1])), (x, above(y["best"], h))], "Evet", 0, (0.1, -0.33))
    arrow(b, [(x, below(y["best"], h)), (x, y["end"] + th)])
    save(fig, "Sekil_2_akis_semalari.png")


# ---------------------------------------------------------------- haritalar
def merc(lon, lat, z):
    n = 256 * 2 ** z
    x = (lon + 180) / 360 * n
    lr = math.radians(lat)
    y = (1 - math.log(math.tan(lr) + 1 / math.cos(lr)) / math.pi) / 2 * n
    return x, y


def basemap(lon0, lat0, lon1, lat1, z):
    """OpenStreetMap standart karoları (© OpenStreetMap katkıcıları), gri tonlu ve açık; dünya piksel koordinatlarında."""
    x0, y0 = merc(lon0, lat1, z); x1, y1 = merc(lon1, lat0, z)
    tx0, ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int(x1 // 256), int(y1 // 256)
    img = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), "white")
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            cache = os.path.join(TILE_CACHE, f"osm_{z}_{tx}_{ty}.png")
            if not os.path.exists(cache):
                url = f"https://tile.openstreetmap.org/{z}/{tx}/{ty}.png"
                req = urllib.request.Request(url, headers={"User-Agent": "academic-route-figure/1.0"})
                open(cache, "wb").write(urllib.request.urlopen(req, timeout=60).read())
                time.sleep(0.2)
            img.paste(Image.open(cache).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    gray = img.convert("L").convert("RGB")
    img = Image.blend(gray, Image.new("RGB", gray.size, "white"), 0.45)
    extent = (tx0 * 256, (tx1 + 1) * 256, (ty1 + 1) * 256, ty0 * 256)
    return img, extent, (x0, x1, y1, y0)


def draw_base(ax, lon0, lat0, lon1, lat1, z):
    img, extent, (x0, x1, yb, yt) = basemap(lon0, lat0, lon1, lat1, z)
    ax.imshow(img, extent=extent, interpolation="lanczos")
    ax.set_xlim(x0, x1); ax.set_ylim(yb, yt)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor(AXIS); s.set_linewidth(0.6)


def marker(ax, x, y, text=None, size=5.2, color=C1, fs=5.5):
    ax.plot(x, y, "o", ms=size, mfc=color, mec="white", mew=0.9, zorder=5)
    if text is not None:
        ax.text(x, y, text, ha="center", va="center", fontsize=fs, color="white", fontweight="bold", zorder=6)


LABEL_OFFSETS = {  # (dx, dy) nokta cinsinden; harita okunurluğu için elle seçildi
    "K1": (7, 0, "left"), "K2": (7, -2, "left"), "K3": (6, 4, "left"), "K4": (-7, 2, "right"),
    "K5": (-6, 5, "right"), "K11": (0, -9, "center"), "K12": (-7, 0, "right"), "K13": (-7, -2, "right"),
    "K15": (7, 0, "left"), "K16": (7, 0, "left"), "K17": (6, -6, "left"),
    "K6": (6, 3, "left"), "K7": (-7, -3, "right"), "K8": (7, -2, "left"), "K9": (-7, 3, "right"),
    "K10": (7, 1, "left"), "K14": (7, -3, "left"),
}
CLUSTER = (34.088, 36.428, 34.200, 36.540)   # Kızkalesi-Narlıkuyu çevresi
MAIN = (32.62, 35.90, 35.08, 37.42)


def label(ax, x, y, code, fs=8, gap=1.0):
    dx, dy, ha = LABEL_OFFSETS[code]
    ax.annotate(code, (x, y), xytext=(dx * gap, dy * gap), textcoords="offset points", ha=ha, va="center",
                fontsize=fs, color=INK, zorder=7,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))


def in_cluster(lon, lat):
    return CLUSTER[0] <= lon <= CLUSTER[2] and CLUSTER[1] <= lat <= CLUSTER[3]


def map_figure(loc, name, route=None, order=None):
    fig = plt.figure(figsize=(FULL_W * CM, FULL_W * CM * 13.2 / 17))
    ax = fig.add_axes([0, 0, 1, 1])
    z = 10
    draw_base(ax, *MAIN, z)
    code_of = {r.Name: (r.Longitude, r.Latitude) for r in loc.itertuples()}
    if route is not None:
        xs, ys = zip(*[merc(lo, la, z) for lo, la in route])
        ax.plot(xs, ys, color=C1, lw=1.4, alpha=0.95, zorder=3, solid_joinstyle="round")
    rank = {k: i + 1 for i, k in enumerate(order)} if order else {}
    for code, (lo, la) in code_of.items():
        if in_cluster(lo, la):
            continue
        x, y = merc(lo, la, z)
        if order:
            marker(ax, x, y, str(rank[code]), size=11, fs=6.5)
        else:
            marker(ax, x, y, size=6)
        label(ax, x, y, code, gap=1.2 if order else 1.0)
    # büyütme alanı çerçevesi
    cx0, cy0 = merc(CLUSTER[0], CLUSTER[3], z); cx1, cy1 = merc(CLUSTER[2], CLUSTER[1], z)
    ax.add_patch(Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fill=False, ec=INK, lw=0.8, zorder=4))
    # büyütme
    ins = fig.add_axes([0.60, 0.04, 0.37, 0.43])
    zi = 13
    draw_base(ins, *CLUSTER, zi)
    for s in ins.spines.values():
        s.set_edgecolor(INK); s.set_linewidth(0.8)
    if route is not None:
        xs, ys = zip(*[merc(lo, la, zi) for lo, la in route])
        ins.plot(xs, ys, color=C1, lw=1.6, zorder=3, solid_joinstyle="round")
    for code, (lo, la) in code_of.items():
        if not in_cluster(lo, la):
            continue
        x, y = merc(lo, la, zi)
        if order:
            marker(ins, x, y, str(rank[code]), size=11, fs=6.5)
        else:
            marker(ins, x, y, size=6.5)
        label(ins, x, y, code, gap=1.2 if order else 1.0)
    # bağlantı çizgisi: çerçeveden büyütmeye
    fig.add_artist(matplotlib.patches.ConnectionPatch(
        xyA=(cx1, cy1), coordsA=ax.transData, xyB=(0, 1), coordsB=ins.transAxes, color=INK, lw=0.6, ls=(0, (3, 2))))
    if order:
        sx, sy = merc(*code_of[order[0]], z); ex, ey = merc(*code_of[order[-1]], z)
        ax.annotate("Başlangıç", (sx, sy), xytext=(8, -12), textcoords="offset points", fontsize=8,
                    color=INK2, ha="left")
        ax.annotate("Bitiş", (ex, ey), xytext=(8, -13), textcoords="offset points", fontsize=8,
                    color=INK2, ha="left")
    ax.text(0.995, 0.005, "Altlık: © OpenStreetMap katkıcıları", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=7, color=INK2,
            bbox=dict(boxstyle="square,pad=0.2", fc="white", ec="none", alpha=0.8))
    # ölçek çubuğu (50 km), sol üstteki boş alanda
    lat_s = 37.30
    km_per_deg = 111.32 * math.cos(math.radians(lat_s))
    lo_a = 32.75; lo_b = lo_a + 50 / km_per_deg
    xa, ya = merc(lo_a, lat_s, z); xb, _ = merc(lo_b, lat_s, z)
    ax.plot([xa, xb], [ya, ya], color=INK, lw=1.4, solid_capstyle="butt", zorder=6)
    ax.annotate("50 km", ((xa + xb) / 2, ya), xytext=(0, 3), textcoords="offset points", ha="center",
                va="bottom", fontsize=8, color=INK, zorder=6)
    # kuzey oku, ölçek çubuğunun altında
    nx, ny0 = merc(32.80, 37.09, z); _, ny1 = merc(32.80, 37.17, z)
    ax.annotate("", xy=(nx, ny1), xytext=(nx, ny0), zorder=6,
                arrowprops=dict(arrowstyle="-|>,head_width=0.25,head_length=0.5", color=INK, lw=1.0))
    ax.annotate("K", (nx, ny1), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                fontsize=8.5, fontweight="bold", color=INK, zorder=6)
    # büyütmede ölçek çubuğu (2 km), sol üst köşede
    lat_i = 36.5285
    lo_c = 34.0925; lo_d = lo_c + 2 / (111.32 * math.cos(math.radians(lat_i)))
    xc, yc = merc(lo_c, lat_i, zi); xd, _ = merc(lo_d, lat_i, zi)
    ins.plot([xc, xd], [yc, yc], color=INK, lw=1.4, solid_capstyle="butt", zorder=6)
    ins.annotate("2 km", ((xc + xd) / 2, yc), xytext=(0, 3), textcoords="offset points", ha="center",
                 va="bottom", fontsize=8, color=INK, zorder=6)
    save(fig, name)


# ---------------------------------------------------------------- tüm başlangıç–bitiş çiftleri
def tr(v, nd=2):
    """Türkçe ondalık virgülü."""
    return f"{v:.{nd}f}".replace(".", ",")


def pairs_chart(path, start="K1", stop="K2"):
    """272 (s, t) çiftinde kuş uçuşu optimumunun karayolundaki fazlalığının dağılımı (%1'lik dilimler)."""
    with open(path, encoding="utf-8") as f:
        ek = json.load(f)
    gaps = np.array([r["gap_pct"] for r in ek["pairs"]])
    ours = next(r["gap_pct"] for r in ek["pairs"] if r["s"] == start and r["t"] == stop)
    med = float(np.median(gaps))
    edges = np.arange(0, math.ceil(gaps.max()) + 1, 1.0)
    counts, _ = np.histogram(gaps, bins=edges)

    fig, ax = plt.subplots(figsize=(9 * CM, 6.2 * CM))
    fig.subplots_adjust(left=0.135, right=0.97, top=0.95, bottom=0.2)
    ax.bar(edges[:-1], counts, width=1.0, align="edge", color=C1, edgecolor="white", linewidth=0.8, zorder=3)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=2.5, color=AXIS)
    ax.set_xlim(0, edges[-1])
    ax.set_xticks(edges[::2] if len(edges) > 12 else edges)
    ax.set_xlabel("Kuş uçuşu optimumunun karayolundaki fazlalığı (%)")
    ax.set_ylabel("Başlangıç–bitiş çifti sayısı")
    top = counts.max()
    ax.set_ylim(0, top * 1.28)
    ax.axvline(med, color=INK, lw=0.8, ls=(0, (4, 2)), zorder=4)
    ax.text(med + 0.12, top * 1.22, f"medyan %{tr(med, 1)}", fontsize=8.5, color=INK, va="top", ha="left")
    k = int(ours // 1)
    ax.annotate(f"Alahan → Tarsus\n%{tr(ours, 1)}", (ours, counts[k] + 0.4), xytext=(ours - 3.65, top * 1.12),
                textcoords="data", fontsize=8.5, color=INK, ha="left", va="top",
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6, shrinkA=1, shrinkB=1))
    ax.plot([ours], [counts[k] + 0.4], "v", ms=3.5, color=INK, zorder=5)
    save(fig, "Sekil_5_tum_ciftler.png")
    print(f"272 çift: medyan %{med:.2f}, Alahan→Tarsus %{ours:.2f}, en çok %{gaps.max():.2f}")


def route_geometry(loc, order, server):
    """Optimum rotanın (boylam, enlem) yol geometrisi; ziyaret sırası aynıysa saklanan dosyadan."""
    if os.path.exists(ROUTE_CACHE):
        with open(ROUTE_CACHE, encoding="utf-8") as f:
            cached = json.load(f)
        if cached["sira"] == order:
            return cached["koordinatlar"]
        print("Ziyaret sırası değişmiş; rota geometrisi OSRM'den yeniden alınıyor.")
    xy = loc.set_index("Name")
    result = osrm.route([(float(xy.at[k, "Longitude"]), float(xy.at[k, "Latitude"])) for k in order], server=server)
    coords = []
    for leg in result["legs"]:
        for lat, lon in leg["geometry"]:
            if not coords or coords[-1] != [round(lon, 6), round(lat, 6)]:
                coords.append([round(lon, 6), round(lat, 6)])
    with open(ROUTE_CACHE, "w", encoding="utf-8") as f:
        json.dump({"sira": order, "kaynak": f"OSRM route servisi, {server} (continue_straight=false)",
                   "tarih": time.strftime("%Y-%m-%d"), "mesafe_km": round(result["distance_km"], 3),
                   "sure_dk": round(result["duration_min"], 2), "koordinatlar": coords},
                  f, ensure_ascii=False, separators=(",", ":"))
    return coords


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Makale şekillerini (1, 2, 4 ve 5) üretir.")
    ap.add_argument("--cikti", default=OUT, help="Şekil klasörü")
    ap.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--istatistik", default=os.path.join(PROJECT, "istatistik_karayolu.xlsx"))
    ap.add_argument("--sunucu", default=osrm.DEFAULT_SERVER, help="OSRM sunucusu (rota geometrisi için)")
    ap.add_argument("--ek-analizler", default=os.path.join(HERE, "ek_analizler.json"),
                    help="makale/ek_analizler.py çıktısı (Şekil 5)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    OUT = args.cikti
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(TILE_CACHE, exist_ok=True)

    loc = pd.read_excel(args.karayolu, sheet_name="Konumlar")
    flowcharts()
    map_figure(loc, "Sekil_1_calisma_alani.png")
    legs = pd.read_excel(args.istatistik, sheet_name="Güzergâh")
    order = list(legs.loc[legs["Yöntem"] == "Held-Karp (optimum)", "Kod"])
    map_figure(loc, "Sekil_4_optimum_rota.png", route=route_geometry(loc, order, args.sunucu), order=order)
    pairs_chart(args.ek_analizler)
