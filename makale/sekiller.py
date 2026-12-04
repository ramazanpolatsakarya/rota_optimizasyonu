"""Makale şekilleri: akış şemaları, çalışma alanı ve optimum rota haritaları, 30 koşu dağılımı.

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
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
from base import osrm  # noqa: E402

ROUTE_CACHE = os.path.join(HERE, "optimum_rota.json")
TILE_CACHE = os.path.join(HERE, ".onbellek")
OUT = os.path.join(HERE, "cikti", "sekiller")

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2 = "#257de0", "#f47230"        # kategorik 1 (GA, rota), kategorik 2 (BT)
plt.rcParams.update({"font.family": "Arial", "font.size": 7.5, "text.color": INK,
                     "axes.edgecolor": AXIS, "mathtext.fontset": "custom", "mathtext.rm": "Arial",
                     "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2})
CM = 1 / 2.54
DPI = 300


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    print("şekil:", path)


# ---------------------------------------------------------------- akış şemaları
def node(ax, x, y, text, kind="proc", w=4.4, h=0.85):
    if kind == "term":
        ax.add_patch(FancyBboxPatch((x - w / 4, y - h / 2.6), w / 2, h / 1.3,
                                    boxstyle=f"round,pad=0,rounding_size={h / 2.6}",
                                    fc="white", ec=INK, lw=0.8))
    elif kind == "dec":
        ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)],
                             closed=True, fc="white", ec=INK, lw=0.8))
    else:
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="white", ec=INK, lw=0.8))
    ax.text(x, y, text, ha="center", va="center", fontsize=7, linespacing=1.25)


def arrow(ax, pts, label=None, label_at=0, label_offset=(0.12, 0.12), ha="left"):
    pts = np.array(pts, dtype=float)
    if len(pts) > 2:
        ax.plot(pts[:-1, 0], pts[:-1, 1], color=INK, lw=0.8, solid_capstyle="butt")
    ax.annotate("", xy=pts[-1], xytext=pts[-2],
                arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.18", lw=0.8, color=INK,
                                shrinkA=0, shrinkB=0))
    if label:
        p = pts[label_at]
        ax.text(p[0] + label_offset[0], p[1] + label_offset[1], label, fontsize=6.5, color=INK2,
                ha=ha, va="bottom")


def flow_axes(ax, height, title):
    ax.set_xlim(0, 8); ax.set_ylim(0, height); ax.set_aspect("equal"); ax.axis("off")
    ax.text(0.1, height - 0.2, title, fontsize=8, fontweight="bold", va="top")


def flowcharts():
    H = 16.6
    fig, (a, b) = plt.subplots(1, 2, figsize=(17 * CM, 17.6 * CM))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01, wspace=0.04)

    # (a) Genetik algoritma (hibrit: her yeni rotaya 2-opt)
    flow_axes(a, H, "(a) Genetik algoritma")
    x, w, h = 4.2, 4.6, 0.85
    y = dict(start=15.4, init=14.2, sel=12.8, cross=11.4, dec1=9.95, mut=8.5, keep=7.1, dec2=5.65, best=4.2, end=3.0)
    node(a, x, y["start"], "Başla", "term", w)
    node(a, x, y["init"], "Başlangıç popülasyonu: P rastgele rota\n(her rotaya 2-opt, uzunluğa göre sırala)", w=w)
    node(a, x, y["sel"], "Sıralamaya dayalı seçimle\n2C ebeveyn seç", w=w)
    node(a, x, y["cross"], "Sıradaki ebeveyn çiftinden çaprazlama\nile çocuk rota üret, 2-opt uygula", w=w)
    node(a, x, y["dec1"], "C çocuk\nüretildi mi?", "dec", 3.2, 1.15)
    node(a, x, y["mut"], "$p_m$ olasılıkla rastgele bir rotaya\naraya ekleme mutasyonu (+2-opt)", w=w)
    node(a, x, y["keep"], "Ebeveyn ve çocuklardan en kısa\nP rotayı koru (elitizm)", w=w)
    node(a, x, y["dec2"], "G nesle\nulaşıldı mı?", "dec", 3.2, 1.15)
    node(a, x, y["best"], "En kısa rotayı döndür", w=w)
    node(a, x, y["end"], "Dur", "term", w)
    for s, t in [("start", "init"), ("init", "sel"), ("sel", "cross")]:
        arrow(a, [(x, y[s] - (0.33 if s == "start" else h / 2)), (x, y[t] + h / 2)])
    arrow(a, [(x, y["cross"] - h / 2), (x, y["dec1"] + 0.575)])
    arrow(a, [(x, y["dec1"] - 0.575), (x, y["mut"] + h / 2)], "Evet", 0, (0.1, -0.33))
    lx = x - w / 2 - 0.35   # sol döngü: C çocuk tamamlanmadıysa çaprazlamaya dön
    arrow(a, [(x - 1.6, y["dec1"]), (lx, y["dec1"]), (lx, y["cross"]), (x - w / 2, y["cross"])],
          "Hayır", 0, (-0.62, 0.05))
    arrow(a, [(x, y["mut"] - h / 2), (x, y["keep"] + h / 2)])
    arrow(a, [(x, y["keep"] - h / 2), (x, y["dec2"] + 0.575)])
    arrow(a, [(x, y["dec2"] - 0.575), (x, y["best"] + h / 2)], "Evet", 0, (0.1, -0.33))
    rx = x + w / 2 + 0.55   # sağ döngü: yeni nesil
    arrow(a, [(x + 1.6, y["dec2"]), (rx, y["dec2"]), (rx, y["sel"]), (x + w / 2, y["sel"])],
          "Hayır", 0, (0.08, 0.05))
    arrow(a, [(x, y["best"] - h / 2), (x, y["end"] + 0.33)])

    # (b) Benzetilmiş tavlama
    flow_axes(b, H, "(b) Benzetilmiş tavlama")
    x = 4.0
    y = dict(start=15.4, init=14.2, nb=12.85, d1=11.45, d2=9.95, acc=8.5, d3=7.05, cool=5.65, d4=4.3,
             best=3.0, end=1.85)
    node(b, x, y["start"], "Başla", "term", w)
    node(b, x, y["init"], "Rastgele başlangıç rotası s\n$T \\leftarrow T_0$,  s* ← s", w=w)
    node(b, x, y["nb"], "Komşu rota s′: rastgele bir parçayı\nters çevir;  ΔC = C(s′) − C(s)", w=w)
    node(b, x, y["d1"], "ΔC < 0 ?", "dec", 3.0, 1.0)
    node(b, x, y["d2"], "exp(−ΔC / T) > R ?\nR ~ U(0, 1)", "dec", 3.9, 1.25)
    node(b, x, y["acc"], "s ← s′\nC(s) < C(s*) ise s* ← s", w=w)
    node(b, x, y["d3"], "Bu sıcaklıkta\nL deneme bitti mi?", "dec", 3.6, 1.15)
    node(b, x, y["cool"], "T ← α · T", w=w)
    node(b, x, y["d4"], "$T \\leq T_{\\min}$ ?", "dec", 3.0, 1.0)
    node(b, x, y["best"], "En iyi rota s*'ı döndür", w=w)
    node(b, x, y["end"], "Dur", "term", w)
    arrow(b, [(x, y["start"] - 0.33), (x, y["init"] + h / 2)])
    arrow(b, [(x, y["init"] - h / 2), (x, y["nb"] + h / 2)])
    arrow(b, [(x, y["nb"] - h / 2), (x, y["d1"] + 0.5)])
    arrow(b, [(x, y["d1"] - 0.5), (x, y["d2"] + 0.625)], "Hayır", 0, (0.1, -0.33))
    l1 = x - w / 2 - 0.25   # ΔC<0: doğrudan kabul
    arrow(b, [(x - 1.5, y["d1"]), (l1, y["d1"]), (l1, y["acc"]), (x - w / 2, y["acc"])], "Evet", 0, (-0.55, 0.05))
    arrow(b, [(x, y["d2"] - 0.625), (x, y["acc"] + h / 2)], "Evet", 0, (0.1, -0.33))
    r1 = x + w / 2 + 0.45   # kabul edilmezse doğrudan L kontrolüne
    arrow(b, [(x + 1.95, y["d2"]), (r1, y["d2"]), (r1, y["d3"]), (x + 1.8, y["d3"])], "Hayır", 0, (0.06, 0.05))
    arrow(b, [(x, y["acc"] - h / 2), (x, y["d3"] + 0.575)])
    arrow(b, [(x, y["d3"] - 0.575), (x, y["cool"] + h / 2)], "Evet", 0, (0.1, -0.33))
    l2 = x - w / 2 - 0.6    # aynı sıcaklıkta yeni komşu
    arrow(b, [(x - 1.8, y["d3"]), (l2, y["d3"]), (l2, y["nb"]), (x - w / 2, y["nb"])], "Hayır", 0, (-0.25, 0.05),
          ha="right")
    arrow(b, [(x, y["cool"] - h / 2), (x, y["d4"] + 0.5)])
    r2 = x + w / 2 + 0.85   # soğumaya devam
    arrow(b, [(x + 1.5, y["d4"]), (r2, y["d4"]), (r2, y["nb"]), (x + w / 2, y["nb"])], "Hayır", 0, (0.05, 0.05))
    arrow(b, [(x, y["d4"] - 0.5), (x, y["best"] + h / 2)], "Evet", 0, (0.1, -0.33))
    arrow(b, [(x, y["best"] - h / 2), (x, y["end"] + 0.33)])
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
    "K10": (7, 1, "left"), "K14": (-7, -2, "right"),
}
CLUSTER = (34.088, 36.428, 34.200, 36.540)   # Kızkalesi-Narlıkuyu çevresi
MAIN = (32.62, 35.90, 35.08, 37.42)


def label(ax, x, y, code, fs=7):
    dx, dy, ha = LABEL_OFFSETS[code]
    ax.annotate(code, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center",
                fontsize=fs, color=INK, zorder=7,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))


def in_cluster(lon, lat):
    return CLUSTER[0] <= lon <= CLUSTER[2] and CLUSTER[1] <= lat <= CLUSTER[3]


def map_figure(loc, name, route=None, order=None):
    fig = plt.figure(figsize=(17 * CM, 13.2 * CM))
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
            marker(ax, x, y, str(rank[code]), size=9.5, fs=5.6)
        else:
            marker(ax, x, y, size=5.5)
        label(ax, x, y, code)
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
            marker(ins, x, y, str(rank[code]), size=10, fs=5.8)
        else:
            marker(ins, x, y, size=6)
        label(ins, x, y, code, fs=7)
    # bağlantı çizgisi: çerçeveden büyütmeye
    fig.add_artist(matplotlib.patches.ConnectionPatch(
        xyA=(cx1, cy1), coordsA=ax.transData, xyB=(0, 1), coordsB=ins.transAxes, color=INK, lw=0.6, ls=(0, (3, 2))))
    if order:
        sx, sy = merc(*code_of[order[0]], z); ex, ey = merc(*code_of[order[-1]], z)
        ax.annotate("Başlangıç", (sx, sy), xytext=(7, -10), textcoords="offset points", fontsize=7,
                    color=INK2, ha="left")
        ax.annotate("Bitiş", (ex, ey), xytext=(7, -11), textcoords="offset points", fontsize=7,
                    color=INK2, ha="left")
    ax.text(0.995, 0.005, "Altlık: © OpenStreetMap katkıcıları", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=5.5, color=INK2,
            bbox=dict(boxstyle="square,pad=0.2", fc="white", ec="none", alpha=0.8))
    # ölçek çubuğu (50 km), sol üstteki boş alanda
    lat_s = 37.30
    km_per_deg = 111.32 * math.cos(math.radians(lat_s))
    lo_a = 32.75; lo_b = lo_a + 50 / km_per_deg
    xa, ya = merc(lo_a, lat_s, z); xb, _ = merc(lo_b, lat_s, z)
    ax.plot([xa, xb], [ya, ya], color=INK, lw=1.4, solid_capstyle="butt", zorder=6)
    ax.annotate("50 km", ((xa + xb) / 2, ya), xytext=(0, 3), textcoords="offset points", ha="center",
                va="bottom", fontsize=6.5, color=INK, zorder=6)
    save(fig, name)


# ---------------------------------------------------------------- 30 koşu dağılımı
def tr(v, nd=2):
    """Türkçe ondalık virgülü."""
    return f"{v:.{nd}f}".replace(".", ",")


def runs_chart(xlsx):
    """Yığılmış nokta grafiği: x = rota uzunluğu, aynı sonuçlar üst üste; her yöntem ayrı panel."""
    runs = pd.read_excel(xlsx, sheet_name="Koşular")
    summ = pd.read_excel(xlsx, sheet_name="Özet")
    opt = float(summ.loc[summ["Yöntem"].str.startswith("Held"), "En iyi (km)"].iloc[0])
    ga = runs.loc[runs["Yöntem"] == "Genetik Algoritma", "Mesafe (km)"].to_numpy()
    sa = runs.loc[runs["Yöntem"] == "Benzetilmiş Tavlama", "Mesafe (km)"].to_numpy()
    u, p = mannwhitneyu(ga, sa, alternative="two-sided")
    print(f"Mann-Whitney U: U={u:.1f}, p={p:.2e}; GA medyan {np.median(ga):.2f}, BT medyan {np.median(sa):.2f}")

    series = [("Genetik algoritma", ga, C1), ("Benzetilmiş tavlama", sa, C2)]

    def columns(vals):
        """Optimumdan itibaren 1 km'lik dilimlere düşen sonuçlar tek sütunda; sütun x'i dilimin en küçük değeri."""
        groups = {}
        for v in sorted(round(float(x), 2) for x in vals):
            groups.setdefault(int(math.floor(v - opt + 1e-9)), []).append(v)
        return [(g[0], g) for g in groups.values()]

    stacks = [columns(v) for _, v, _ in series]
    heights = [max(len(g) for _, g in st) for st in stacks]
    fig, axes = plt.subplots(2, 1, figsize=(8.5 * CM, 8.4 * CM), sharex=True,
                             gridspec_kw=dict(height_ratios=[h + 5 for h in heights]))
    fig.subplots_adjust(left=0.05, right=0.97, top=0.97, bottom=0.11, hspace=0.12)
    ms = 3.6
    for ax, (name, vals, col), st, h in zip(axes, series, stacks, heights):
        ax.set_ylim(0.2, h + 4.6)
        ax.set_yticks([])
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(axis="x", length=2.5, color=AXIS)
        ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
        for x, group in st:
            for k, v in enumerate(group, start=1):
                hit = abs(v - opt) < 0.005
                ax.plot([x], [k], "o", ms=ms, ls="none", zorder=3,
                        mfc=col if (hit or x != opt) else "white", mec=col if (x == opt and not hit) else "white",
                        mew=0.8 if (x == opt and not hit) else 0.5)
            if len(group) >= 2:
                ax.text(x + 1.0, len(group), f"{len(group)}", ha="left", va="center", fontsize=6.2, color=INK2)
        ax.axvline(opt, color=INK, lw=0.8, ls=(0, (4, 2)), zorder=2)
        hits = int(np.sum(np.abs(vals - opt) < 0.005))
        ax.text(1.0, 1.0, name, transform=ax.transAxes, ha="right", va="top", fontsize=7.5, fontweight="bold")
        ax.text(1.0, 1.0, f"\nort. {tr(np.mean(vals))} km · std. sapma {tr(np.std(vals, ddof=1))} km · "
                          f"optimum {hits}/{len(vals)}", transform=ax.transAxes, ha="right", va="top",
                fontsize=6.5, color=INK2, linespacing=1.6)
    axes[-1].set_xlim(676, 780)
    axes[-1].set_xlabel("Rota uzunluğu (km)")
    axes[-1].xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
    axes[0].annotate(f"Held-Karp optimumu\n{tr(opt)} km", (opt, heights[0] + 3.2), xytext=(6, 0),
                     textcoords="offset points", ha="left", va="center", fontsize=6.3, color=INK)
    save(fig, "Sekil_5_kosu_dagilimi.png")
    return u, p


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
    ap = argparse.ArgumentParser(description="Makale şekillerini (1, 2, 4, 5) üretir.")
    ap.add_argument("--cikti", default=OUT, help="Şekil klasörü")
    ap.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--istatistik", default=os.path.join(PROJECT, "istatistik_karayolu.xlsx"))
    ap.add_argument("--sunucu", default=osrm.DEFAULT_SERVER, help="OSRM sunucusu (rota geometrisi için)")
    args = ap.parse_args()
    OUT = args.cikti
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(TILE_CACHE, exist_ok=True)

    loc = pd.read_excel(args.karayolu, sheet_name="Konumlar")
    flowcharts()
    map_figure(loc, "Sekil_1_calisma_alani.png")
    legs = pd.read_excel(args.istatistik, sheet_name="Güzergâh")
    order = list(legs.loc[legs["Yöntem"] == "Held-Karp (optimum)", "Kod"])
    map_figure(loc, "Sekil_4_optimum_rota.png", route=route_geometry(loc, order, args.sunucu), order=order)
    runs_chart(args.istatistik)
