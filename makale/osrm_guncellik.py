"""Saklanan karayolu matrislerini OSRM'nin bugünkü verisiyle karşılaştırır; sonuç makale/osrm_guncellik.json'a yazılır.

Matrisler bir kez üretilip saklandığı için deneyler yeniden üretilebilir; ancak demo sunucusunun OpenStreetMap
verisi zamanla güncellenir. Yazılımın "Karayolu" satırı rotayı OSRM'den anlık sorguladığından Şekil 3'teki
değer saklanan matrisle bulunan optimumdan biraz farklı olabilir. Bu betik aynı sorguyu yineler, değişen
çiftleri listeler ve mesafe ile süre optimumlarının bugünkü veriyle değişip değişmediğine bakar.

Kullanım (proje kökünden; OSRM sunucusuna bağlanır, bir kez çalıştırılıp sonuç saklanır):
    python makale/osrm_guncellik.py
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


def optimum(M):
    seq = HeldKarpSolver(M, 0, 1).solve()[0].sequence
    return [0] + [s - 1 for s in seq] + [1]


def cost(M, path):
    return float(sum(M[path[i]][path[i + 1]] for i in range(len(path) - 1)))


def main():
    ap = argparse.ArgumentParser(description="Saklanan OSRM matrislerinin bugünkü veriyle karşılaştırılması.")
    ap.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    ap.add_argument("--sunucu", default=osrm.DEFAULT_SERVER)
    ap.add_argument("--esik-km", type=float, default=0.01, help="Değişmiş sayılacak en küçük mesafe farkı")
    ap.add_argument("--cikti", default=os.path.join(HERE, "osrm_guncellik.json"))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        data = Data(args.karayolu)
    D0, T0 = np.asarray(data.distance_matrix, float), np.asarray(data.duration_matrix, float)
    names = list(data.location_names)
    loc = pd.read_excel(args.karayolu, sheet_name="Konumlar").set_index("Name")
    pts = [(float(loc.at[n, "Longitude"]), float(loc.at[n, "Latitude"])) for n in names]
    dist, dur, _ = osrm.table(pts, server=args.sunucu)
    D1, T1 = np.asarray(dist, float), np.asarray(dur, float)

    changed = [{"etap": f"{names[a]}-{names[b]}", "km_once": round(D0[a, b], 3), "km_simdi": round(D1[a, b], 3),
                "min_once": round(T0[a, b], 2), "min_simdi": round(T1[a, b], 2)}
               for a, b in np.argwhere((np.abs(D1 - D0) > args.esik_km) | (np.abs(T1 - T0) > 0.05))]
    out = {"tarih": time.strftime("%Y-%m-%d"), "sunucu": args.sunucu, "cift_sayisi": len(names) * (len(names) - 1),
           "degisen": changed, "km_max_fark": round(float(np.abs(D1 - D0).max()), 3),
           "min_max_fark": round(float(np.abs(T1 - T0).max()), 2)}
    for key, M0, M1 in (("mesafe_opt", D0, D1), ("sure_opt", T0, T1)):
        p0, p1 = optimum(M0), optimum(M1)
        out[key] = {
            "once": round(cost(M0, p0), 2), "simdi": round(cost(M1, p1), 2),
            "sira_ayni": p0 == p1,
            # Bugünkü optimum farklı bir sıraysa: saklanan optimumun sırası bugünkü veriyle ne kadar uzun?
            "saklanan_sira_simdi": round(cost(M1, p0), 2),
            "simdiki_sira": [names[i] for i in p1],
        }
    with open(args.cikti, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(changed)} çift değişmiş (en büyük fark {out['km_max_fark']} km, {out['min_max_fark']} min)")
    for k in ("mesafe_opt", "sure_opt"):
        v = out[k]
        print(f"{k}: {v['once']} -> {v['simdi']}; sıra aynı: {v['sira_ayni']}; saklanan sıra bugün {v['saklanan_sira_simdi']}")
    print("Çıktı:", args.cikti)


if __name__ == "__main__":
    main()
