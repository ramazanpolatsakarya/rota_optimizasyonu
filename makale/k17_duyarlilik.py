"""Göksu Deltası (K17) temsil noktasının duyarlılığı; sonuçlar makale/k17_duyarlilik.json'a yazılır.

Geniş bir alan olan Göksu Deltası tek bir yol noktasıyla temsil edilir. Bu betik, saklanan karayolu
matrisinde K17'nin satır ve sütununu deltadaki iki kuş gözlem kulesinin OSRM değerleriyle değiştirir ve
mesafe ile süre optimumlarını Held-Karp ile yeniden bulur. Mevcut nokta da bugünkü OSRM verisiyle
sorgulanır; saklanan matrisle farkı, OSRM verisinin matris üretildiğinden beri ne kadar değiştiğini gösterir.

Kullanım (proje kökünden; OSRM sunucusuna bağlanır, bir kez çalıştırılıp sonuç saklanır):
    python makale/k17_duyarlilik.py
"""
import argparse
import contextlib
import io
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
from base import osrm  # noqa: E402
from base.data import Data  # noqa: E402
from hk.held_karp import HeldKarpSolver  # noqa: E402

# OpenStreetMap'te deltadaki leisure=bird_hide kayıtları (yol düğümlerinin ortalaması), 2026-12-06
VARIANTS = {
    "mevcut": {"ad": "Mevcut temsil noktası", "osm": None},
    "dogu_kule": {"ad": "Paradeniz kıyısındaki kuş gözlem kulesi", "osm": "way/1324937316", "lat": 36.287134, "lon": 33.983250},
    "bati_kule": {"ad": "Batıdaki kuş gözlem kulesi (Observation Tower)", "osm": "way/284264958", "lat": 36.295526, "lon": 33.934223},
}


def haversine_km(lat1, lon1, lat2, lon2, r=6371.0088):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dlmb = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))


def solve(M, names):
    seq = HeldKarpSolver(M, 0, 1).solve()[0].sequence
    path = [0] + [s - 1 for s in seq] + [1]
    return [names[i] for i in path], path


def cost(M, path):
    return float(sum(M[path[i]][path[i + 1]] for i in range(len(path) - 1)))


def main():
    ap = argparse.ArgumentParser(description="K17 (Göksu Deltası) temsil noktasının duyarlılığı.")
    ap.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--sunucu", default=osrm.DEFAULT_SERVER)
    ap.add_argument("--cikti", default=os.path.join(HERE, "k17_duyarlilik.json"))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        data = Data(args.karayolu)
    D0, T0 = np.asarray(data.distance_matrix, float), np.asarray(data.duration_matrix, float)
    names = list(data.location_names)
    k = names.index("K17")
    loc = pd.read_excel(args.karayolu, sheet_name="Konumlar").set_index("Name")
    base_pts = [(float(loc.at[n, "Longitude"]), float(loc.at[n, "Latitude"])) for n in names]
    VARIANTS["mevcut"].update(lat=base_pts[k][1], lon=base_pts[k][0])

    base_d_order, base_path = solve(D0, names)
    base_t_order, base_t_path = solve(T0, names)
    out = {"tarih": time.strftime("%Y-%m-%d %H:%M"), "sunucu": args.sunucu, "varyantlar": {}}
    for key, v in VARIANTS.items():
        pts = list(base_pts)
        pts[k] = (v["lon"], v["lat"])
        dist, dur, snaps = osrm.table(pts, server=args.sunucu)
        dist, dur = np.asarray(dist, float), np.asarray(dur, float)
        D, T = D0.copy(), T0.copy()  # yalnızca K17'nin satır ve sütunu güncellenir
        D[k, :], D[:, k], T[k, :], T[:, k] = dist[k, :], dist[:, k], dur[k, :], dur[:, k]
        d_order, d_path = solve(D, names)
        t_order, t_path = solve(T, names)
        legs = [(d_path[i], d_path[i + 1]) for i in range(len(d_path) - 1) if k in (d_path[i], d_path[i + 1])]
        r = {
            **v, "uzaklik_mevcut_km": round(haversine_km(v["lat"], v["lon"], VARIANTS["mevcut"]["lat"], VARIANTS["mevcut"]["lon"]), 2),
            "baglanma_m": round(float(snaps[k]["distance_m"]), 1), "yol_adi": snaps[k]["name"],
            "mesafe_opt": {"km": round(cost(D, d_path), 2), "min": round(cost(T, d_path), 1), "sira": d_order,
                           "sira_ayni": d_order == base_d_order},
            "sure_opt": {"km": round(cost(D, t_path), 2), "min": round(cost(T, t_path), 1), "sira": t_order,
                         "sira_ayni": t_order == base_t_order},
            "k17_etap_hizi_kmsa": round(sum(D[a, b] for a, b in legs) / sum(T[a, b] for a, b in legs) * 60, 1),
            "k17_satir_sutun_fark": {"km_max": round(float(max(np.abs(dist[k, :] - D0[k, :]).max(), np.abs(dist[:, k] - D0[:, k]).max())), 3),
                                     "min_max": round(float(max(np.abs(dur[k, :] - T0[k, :]).max(), np.abs(dur[:, k] - T0[:, k]).max())), 2)},
        }
        out["varyantlar"][key] = r
        print(f"{key}: bağlanma {r['baglanma_m']} m; mesafe optimumu {r['mesafe_opt']['km']} km / {r['mesafe_opt']['min']} dk "
              f"(sıra aynı: {r['mesafe_opt']['sira_ayni']}); süre optimumu {r['sure_opt']['min']} dk "
              f"(sıra aynı: {r['sure_opt']['sira_ayni']}); K17 etap hızı {r['k17_etap_hizi_kmsa']} km/sa")
        time.sleep(1.0)  # demo sunucusunu yormamak için
    out["temel"] = {"mesafe_km": round(cost(D0, base_path), 2), "mesafe_min": round(cost(T0, base_path), 1),
                    "sure_min": round(cost(T0, base_t_path), 1)}
    with open(args.cikti, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("Çıktı:", args.cikti)


if __name__ == "__main__":
    main()
