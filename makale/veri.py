"""Makale metnindeki tüm sayıları tek dosyada (data.json) toplar; belge.js metni bu dosyadan üretir.

Kullanım (proje kökünden):
    python makale/veri.py

Girdiler: Kitap1.xlsx (kuş uçuşu), Kitap1_karayolu.xlsx (OSRM matrisleri),
istatistik_karayolu.xlsx ve istatistik_kusucusu.xlsx (src/benchmark.py çıktıları).
"""
import argparse
import contextlib
import io
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
from base.data import Data  # noqa: E402
from hk.held_karp import HeldKarpSolver  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser(description="Makale sayılarını data.json dosyasına yazar.")
    p.add_argument("--karayolu", default=os.path.join(PROJECT, "Kitap1_karayolu.xlsx"))
    p.add_argument("--kusucusu", default=os.path.join(PROJECT, "Kitap1.xlsx"))
    p.add_argument("--istatistik", default=os.path.join(PROJECT, "istatistik_karayolu.xlsx"))
    p.add_argument("--istatistik-kusucusu", default=os.path.join(PROJECT, "istatistik_kusucusu.xlsx"))
    p.add_argument("--ek-analizler", default=os.path.join(HERE, "ek_analizler.json"),
                   help="makale/ek_analizler.py çıktısı (tüm (s, t) çiftleri, Held-Karp ölçeklenebilirliği)")
    p.add_argument("--k17", default=os.path.join(HERE, "k17_duyarlilik.json"),
                   help="makale/k17_duyarlilik.py çıktısı (Göksu Deltası temsil noktası duyarlılığı)")
    p.add_argument("--guncellik", default=os.path.join(HERE, "osrm_guncellik.json"),
                   help="makale/osrm_guncellik.py çıktısı (saklanan matrislerin bugünkü OSRM verisiyle karşılaştırması)")
    p.add_argument("--cikti", default=os.path.join(HERE, "data.json"))
    return p.parse_args()


def main():
    args = parse_args()
    with contextlib.redirect_stdout(io.StringIO()):
        road = Data(args.karayolu)
        air = Data(args.kusucusu)
    D, T, A = road.distance_matrix, road.duration_matrix, air.distance_matrix
    names = list(road.location_names)
    n = len(names)

    def cost(M, seq):
        p = [0] + [s - 1 for s in seq] + [1]
        return float(sum(M[p[i]][p[i + 1]] for i in range(len(p) - 1)))

    def order(seq):
        return [names[0]] + [names[s - 1] for s in seq] + [names[1]]

    def solve(M):
        return HeldKarpSolver(M, 0, 1).solve()[0].sequence

    xl = pd.read_excel(args.istatistik, sheet_name=None)
    summ, runs, legs_all = xl["Özet"], xl["Koşular"], xl["Güzergâh"]
    params = xl["Parametreler"].set_index("Parametre")
    summary = summ.to_dict("records")
    for r in summary:
        if r["Ort. son iyileşme adımı"] != "-":
            r["Ort. son iyileşme adımı"] = round(float(r["Ort. son iyileşme adımı"]), 1)
    hk_legs = legs_all[legs_all["Yöntem"] == "Held-Karp (optimum)"].to_dict("records")
    opt = float(summ.loc[summ["Yöntem"] == "Held-Karp (kesin)", "En iyi (km)"].iloc[0])
    ga_row = summ[summ["Yöntem"] == "Genetik Algoritma"].iloc[0]

    ga = runs[runs["Yöntem"] == "Genetik Algoritma"]["Mesafe (km)"].to_numpy()
    sa = runs[runs["Yöntem"] == "Benzetilmiş Tavlama"]["Mesafe (km)"].to_numpy()
    # Tüm koşular aynı sonucu verdiyse iki dağılımı karşılaştıracak bir test anlamlı değildir.
    mw = mannwhitneyu(ga, sa, alternative="two-sided") if np.ptp(np.concatenate([ga, sa])) > 0.005 else None
    non_opt = [round(float(x), 2) for x in ga if x - opt > 0.05]
    mode_val, mode_cnt = Counter(non_opt).most_common(1)[0] if non_opt else (None, 0)
    closest = min(non_opt) if non_opt else None

    def found(df, method):
        """Optimuma ulaşma ve en iyi çözümün bulunduğu son iyileşme adımının özeti."""
        r = df[df["Yöntem"] == method]
        steps = r["Son iyileşme adımı"].astype(float)
        return {"hits": int((r["Optimum"] == "Evet").sum()), "runs": len(r),
                "step_mean": round(float(steps.mean()), 1), "step_min": int(steps.min()),
                "step_max": int(steps.max()), "step0": int((steps == 0).sum()),
                "opt_routes": int(r.loc[r["Optimum"] == "Evet", "Rota"].nunique())}

    models = []
    for lab, s in [("Kuş uçuşu mesafe", solve(A)), ("Karayolu mesafe", solve(D)), ("Karayolu süre", solve(T))]:
        models.append({"Amaç": lab, "air": round(cost(A, s), 2), "road": round(cost(D, s), 2),
                       "time": round(cost(T, s), 1), "order": order(s)})
    m_air, m_road, m_time = models

    # En yakın komşu sezgiseli (karşılaştırma ölçütü): K1'den başlayıp her adımda karayolu mesafesine göre
    # en yakın ziyaret edilmemiş ara noktaya gider, en sonda K2'de biter.
    left, cur, nn_seq = set(range(2, n)), 0, []
    while left:
        nxt = min(left, key=lambda j: (D[cur][j], j))
        nn_seq.append(nxt + 1)
        left.remove(nxt)
        cur = nxt

    iu = np.triu_indices(n, 1)
    ratio = ((D + D.T) / 2)[iu] / A[iu]
    asym = np.abs(D - D.T)
    i_max, j_max = np.unravel_index(np.argmax(asym), asym.shape)
    sub = asym[1:, 1:]

    snaps = pd.read_excel(args.karayolu, sheet_name="Baglanti")
    air_summ = pd.read_excel(args.istatistik_kusucusu, sheet_name="Özet")
    air_runs = pd.read_excel(args.istatistik_kusucusu, sheet_name="Koşular")
    air_ga = air_summ[air_summ["Yöntem"] == "Genetik Algoritma"].iloc[0]
    air_hk = air_summ[air_summ["Yöntem"] == "Held-Karp (kesin)"].iloc[0]

    longest = max(hk_legs[1:], key=lambda r: r["Ara mesafe (km)"])

    # Mesafe bakımından eşit uzunluktaki optimum rotalar (GA ve BT koşularında bulunanlar)
    opt_orders = sorted(set(runs.loc[runs["Optimum"] == "Evet", "Rota"]))
    # K1 duyarlılığı: Alahan kavşağındaki dönüş kısıtı olmasaydı (K1'den çıkışlar = K1'e varışlar)
    D_k1 = np.array(D, dtype=float)
    D_k1[0, :] = D[:, 0]
    s_k1 = solve(D_k1)
    k1_km = cost(D_k1, s_k1)
    k1_sens = {"km": round(k1_km, 2), "diff_km": round(k1_km - opt, 2),
               "diff_pct": round((k1_km - opt) / opt * 100, 1), "order": order(s_k1),
               "same_as_opt": " → ".join(order(s_k1)) in opt_orders}

    with open(args.ek_analizler, encoding="utf-8") as f:
        ek = json.load(f)
    with open(args.k17, encoding="utf-8") as f:
        k17 = json.load(f)
    with open(args.guncellik, encoding="utf-8") as f:
        guncellik = json.load(f)
    data = {
        "summary": summary,
        "hk_legs": hk_legs,
        "ga_median": float(ga_row["Medyan (km)"]),
        "ga_worst_gap": float(ga_row["En kötü sapma (%)"]),
        "locations": pd.read_excel(args.karayolu, sheet_name="Konumlar")[
            ["Name", "Longitude", "Latitude"]].to_dict("records"),
        "mw_u": float(mw.statistic) if mw else None, "mw_p": float(mw.pvalue) if mw else None,
        "ga_mode_val": mode_val, "ga_mode_cnt": mode_cnt,
        "ga_closest": closest, "ga_closest_gap": round((closest - opt) / opt * 100, 2) if closest else None,
        "found": {"ga": found(runs, "Genetik Algoritma"), "sa": found(runs, "Benzetilmiş Tavlama"),
                  "ga0": found(runs, "GA (2-opt'suz)"), "ms": found(runs, "Çok başlangıçlı 2-opt"),
                  "ga0eq": found(runs, "GA (2-opt'suz, eşit bütçe)"), "ga0eq1": found(runs, "GA (2-opt'suz, eşit bütçe, p_m = 1)")},
        # Eşit bütçe: 2-opt'lu GA'nın beklenen aday çözüm sayısı ve 2-opt'suz GA'nın buna karşılık gelen nesil sayıları
        "eq_budget": {"budget": int(params.loc["Eşit bütçe: 2-opt'lu GA'nın beklenen değerlendirme sayısı", "Değer"]),
                      "moves": int(params.loc["2-opt turu başına denenen hamle", "Değer"]),
                      "gens": int(params.loc["GA (2-opt'suz, eşit bütçe): nesil sayısı", "Değer"]),
                      "gens1": int(params.loc["GA (2-opt'suz, eşit bütçe, p_m = 1): nesil sayısı", "Değer"])},
        "ms_passes": float(params.loc["Çok başlangıçlı 2-opt: başlangıç başına ort. 2-opt turu", "Değer"]),
        "ms_starts": int(params.loc["Çok başlangıçlı 2-opt başlangıç sayısı", "Değer"]),
        "pairs_lt1": sum(r["gap_pct"] < 1 for r in ek["pairs"]),
        "models": models,
        "nn": {"km": round(cost(D, nn_seq), 2), "min": round(cost(T, nn_seq), 1), "order": order(nn_seq),
               "over_opt_km": round(cost(D, nn_seq) - opt, 2),
               "over_opt_pct": round((cost(D, nn_seq) - opt) / opt * 100, 1)},
        "air_route_extra_km": round(m_air["road"] - m_road["road"], 2),
        "air_route_extra_pct": round((m_air["road"] - m_road["road"]) / m_road["road"] * 100, 1),
        "air_route_extra_min": round(m_air["time"] - m_road["time"], 1),
        "time_saving_min": round(m_road["time"] - m_time["time"], 1),
        "time_extra_km": round(m_time["road"] - m_road["road"], 2),
        "time_saving_pct": round((m_road["time"] - m_time["time"]) / m_road["time"] * 100, 1),
        "time_extra_pct": round((m_time["road"] - m_road["road"]) / m_road["road"] * 100, 2),
        "air_underestimate_pct": round((1 - m_air["air"] / m_air["road"]) * 100, 1),
        "opt_orders": opt_orders,
        "k1_sens": k1_sens,
        "pairs": ek["pairs_summary"],
        "scaling": ek["scaling"],
        "ek_tekrar": ek["tekrar"],
        "k17": k17,
        "osrm_guncellik": guncellik,
        "ratio": {"mean": round(float(ratio.mean()), 2), "median": round(float(np.median(ratio)), 2),
                  "min": round(float(ratio.min()), 2), "max": round(float(ratio.max()), 2)},
        "asym": {"mean": round(float(asym[iu].mean()), 2), "max": round(float(asym.max()), 2),
                 "max_pair": [names[i_max], names[j_max]],
                 "mean_wo_k1": round(float(sub[np.triu_indices(n - 1, 1)].mean()), 2),
                 "k1_out_minus_in": round(float(np.mean(D[0, 1:] - D[1:, 0])), 2)},
        "snap_max_m": round(float(snaps["Bağlanma uzaklığı (m)"].max())),
        "snap_m": {k: round(float(v), 1) for k, v in zip(snaps["Kod"], snaps["Bağlanma uzaklığı (m)"])},
        "longest_leg": {"from": hk_legs[longest["Sıra"] - 1]["Kod"], "to": longest["Kod"],
                        "km": longest["Ara mesafe (km)"], "min": longest["Ara süre (dk)"]},
        "air_exp": {"opt": float(air_hk["En iyi (km)"]), "hk_sec": float(air_hk["Ort. çalışma süresi (sn)"]),
                    "ga_hits": air_ga["Optimuma ulaşma"], "ga_mean": float(air_ga["Ortalama (km)"]),
                    "ga": found(air_runs, "Genetik Algoritma"), "sa": found(air_runs, "Benzetilmiş Tavlama"),
                    "ga0": found(air_runs, "GA (2-opt'suz)"), "ms": found(air_runs, "Çok başlangıçlı 2-opt"),
                    "ga0eq": found(air_runs, "GA (2-opt'suz, eşit bütçe)"), "ga0eq1": found(air_runs, "GA (2-opt'suz, eşit bütçe, p_m = 1)")},
        "ga_opt_routes": sorted(set(runs[(runs["Yöntem"] == "Genetik Algoritma")
                                         & (runs["Optimum"] == "Evet")]["Rota"])),
    }
    with open(args.cikti, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1,
                  default=lambda o: o.item() if hasattr(o, "item") else str(o))

    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Optimum {opt:.2f} km, {hk_legs[-1]['Kümülatif süre (dk)']} dk: " + " → ".join(m_road["order"]))
    if mw:
        print(f"Mann-Whitney U = {data['mw_u']:.0f}, p = {data['mw_p']:.2e}")
    for k, v in data["found"].items():
        print(f"{k.upper()}: optimum {v['hits']}/{v['runs']}, son iyileşme adımı ort. {v['step_mean']} "
              f"(en az {v['step_min']}, en çok {v['step_max']}; ilk adımda {v['step0']}), farklı optimum rota {v['opt_routes']}")
    for m in models:
        print(f"{m['Amaç']:18s} kuş {m['air']:7.2f}  yol {m['road']:7.2f}  süre {m['time']:6.1f}")
    print(f"K1 duyarlılığı: {k1_sens['km']} km ({k1_sens['diff_pct']}%), sıra optimumlardan biri: {k1_sens['same_as_opt']}")
    print(f"Tüm çiftler: {ek['pairs_summary']}")
    print("Çıktı:", args.cikti)


if __name__ == "__main__":
    main()
