"""Uzun süren iki ek analiz; sonuçlar makale/ek_analizler.json dosyasına yazılır, veri.py oradan okur.

1. Tüm başlangıç–bitiş çiftleri: 17 alanın 272 sıralı (s, t) çiftinin her biri için kuş uçuşu ve
   karayolu optimumları Held-Karp ile bulunur; kuş uçuşu optimumunun karayolundaki fazlalığı hesaplanır.
2. Held-Karp ölçeklenebilirliği (Tablo 6): U(1, 100) rastgele asimetrik matrislerle çalışma süresi
   (her boyut için tekrarların medyanı) ve dinamik programlama tablolarının belleği.

Kullanım (proje kökünden; birkaç dakika sürer, süre ölçümü için makinede başka yük olmamalı):
    python makale/ek_analizler.py
"""
import argparse
import contextlib
import io
import json
import math
import os
import platform
import statistics
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
from base.data import Data  # noqa: E402
from hk.held_karp import HeldKarpSolver  # noqa: E402


def cost(M, s, t, seq):
    p = [s] + [x - 1 for x in seq] + [t]
    return float(sum(M[p[i]][p[i + 1]] for i in range(len(p) - 1)))


def all_pairs(road, air):
    """Her (s, t) için karayolu optimumu ile kuş uçuşu optimumunun karayolu uzunluğunu karşılaştırır."""
    D, A = np.asarray(road.distance_matrix), np.asarray(air.distance_matrix)
    names = list(road.location_names)
    n = len(names)
    rows, t0 = [], time.perf_counter()
    for s in range(n):
        for t in range(n):
            if s == t:
                continue
            sr = HeldKarpSolver(D, s, t).solve()[0].sequence
            sa = HeldKarpSolver(A, s, t).solve()[0].sequence
            road_km, air_road_km = cost(D, s, t, sr), cost(D, s, t, sa)
            rows.append({
                "s": names[s], "t": names[t],
                "road_opt_km": round(road_km, 3),
                "air_route_road_km": round(air_road_km, 3),
                "air_route_air_km": round(cost(A, s, t, sa), 3),
                "gap_km": round(air_road_km - road_km, 3),
                "gap_pct": round((air_road_km - road_km) / road_km * 100, 3),
                "same_order": sr == sa,
            })
    elapsed = time.perf_counter() - t0
    g = np.array([r["gap_pct"] for r in rows])
    under = np.array([(1 - r["air_route_air_km"] / r["air_route_road_km"]) * 100 for r in rows])
    summary = {
        "pairs": len(rows), "problems": 2 * len(rows), "hk_total_sec": round(elapsed, 1),
        "same_order": int(sum(r["same_order"] for r in rows)),
        "gap_pct": {"mean": round(float(g.mean()), 2), "median": round(float(np.median(g)), 2),
                    "min": round(float(g.min()), 2), "max": round(float(g.max()), 2),
                    "q1": round(float(np.percentile(g, 25)), 2), "q3": round(float(np.percentile(g, 75)), 2)},
        "gap_km_mean": round(float(np.mean([r["gap_km"] for r in rows])), 2),
        "underestimate_pct": {"mean": round(float(under.mean()), 1), "min": round(float(under.min()), 1),
                              "max": round(float(under.max()), 1)},
    }
    return summary, rows


def scaling(sizes, repeats, seed):
    rng = np.random.default_rng(seed)
    out = []
    for m in sizes:
        n = m + 2
        M = rng.uniform(1, 100, (n, n))
        np.fill_diagonal(M, 0)
        times = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            HeldKarpSolver(M, 0, 1).solve()
            times.append(time.perf_counter() - t0)
        out.append({"m": m, "n": n, "perms": float(math.factorial(m)),
                    "sec_median": round(statistics.median(times), 3),
                    # dinamik programlama tablosu (float64) ve önceki nokta tablosu (int8): 2^m · m · 9 bayt
                    "mem_mib": round((2 ** m) * m * 9 / 2 ** 20, 1)})
        print(f"  m={m:2d}: {out[-1]['sec_median']:.3f} sn (medyan), {out[-1]['mem_mib']} MiB")
    return out


def main():
    ap = argparse.ArgumentParser(description="Tüm (s, t) çiftleri ve Held-Karp ölçeklenebilirliği.")
    ap.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--kusucusu", default=os.path.join(PROJECT, "Kitap1.xlsx"))
    ap.add_argument("--tekrar", type=int, default=5, help="Ölçeklenebilirlikte her boyut için tekrar sayısı")
    ap.add_argument("--cikti", default=os.path.join(HERE, "ek_analizler.json"))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        road, air = Data(args.karayolu), Data(args.kusucusu)

    print("Tüm başlangıç–bitiş çiftleri...")
    summary, rows = all_pairs(road, air)
    print(f"  {summary['pairs']} çift, aynı sıra {summary['same_order']}, fark %{summary['gap_pct']}")
    print("Held-Karp ölçeklenebilirliği...")
    scale = scaling((10, 12, 14, 15, 16, 18, 20), args.tekrar, seed=0)

    with open(args.cikti, "w", encoding="utf-8") as f:
        json.dump({"tarih": time.strftime("%Y-%m-%d %H:%M"), "python": platform.python_version(),
                   "numpy": np.__version__, "tekrar": args.tekrar,
                   "pairs_summary": summary, "pairs": rows, "scaling": scale},
                  f, ensure_ascii=False, indent=1)
    print("Çıktı:", args.cikti)


if __name__ == "__main__":
    main()
