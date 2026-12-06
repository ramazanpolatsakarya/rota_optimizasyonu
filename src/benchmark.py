"""GA, BT, Held-Karp ve iki karşılaştırma yöntemi için çoklu koşu istatistikleri (makale tabloları).

Karşılaştırma yöntemleri GA'nın başarısında yerel aramanın payını gösterir:
    GA (2-opt'suz)        aynı GA, yeni rotalara 2-opt uygulanmadan
    GA (2-opt'suz, eşit bütçe)
                          2-opt'suz GA, 2-opt'lu GA kadar aday çözüm değerlendirecek nesil sayısıyla
    GA (2-opt'suz, eşit bütçe, p_m = 1)
                          aynısı, her nesilde bir mutasyonla
    Çok başlangıçlı 2-opt  rastgele rotalara 2-opt'u yerel optimuma kadar uygular, en iyisini tutar

Bütçe, değerlendirilen aday çözüm sayısıdır: oluşturulan her rota ve 2-opt'un denediği her hamle
(bir turda m(m-1)/2 hamle) birer aday sayılır; BT'de her komşu denemesi bir adaydır.

Kullanım (proje kökünden):
    python src/benchmark.py
    python src/benchmark.py --veri Kitap1.xlsx --kosu 30 --cikti istatistik.xlsx
    python src/benchmark.py --help

GA ve BT her koşuda farklı bir tohumla (tohum + koşu no - 1) çalışır; aynı komut aynı
sonuçları üretir. Held-Karp bir kez çalışır ve kesin optimumu verir; sapma (%) bu
optimuma göre hesaplanır. Varsayılan parametreler arayüzdekilerle aynıdır.

Excel çıktısındaki sayfalar:
    Özet         Yöntem başına en iyi, ortalama, std. sapma, en kötü, medyan, optimuma
                 ulaşma sayısı, ortalama sapma ve süre
    Koşular      Her koşunun mesafesi, sapması, süresi, son iyileşme adımı ve rotası
    Güzergâh     Optimum ve her yöntemin en iyi rotası için ara ve kümülatif mesafeler
    Parametreler Veri dosyası, başlangıç/bitiş ve algoritma parametreleri
"""

import argparse
import contextlib
import io
import os
import platform
import random
import statistics
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

from base.data import Data
from ga.population import PopulationGA
from ga.route import RouteGA
from hk.held_karp import MAX_INTERMEDIATE, HeldKarpSolver
from sa.population import PopulationSA

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPT_TOLERANCE_KM = 1e-6


def parse_args():
    p = argparse.ArgumentParser(description="GA, BT ve Held-Karp için çoklu koşu istatistikleri.")
    p.add_argument("--veri", default=os.path.join(PROJECT_DIR, "Kitap1.xlsx"),
                   help="Konum dosyası (.xlsx/.csv; Name, Latitude, Longitude sütunları)")
    p.add_argument("--baslangic", type=int, default=0, help="Başlangıç noktasının sıra no'su (0 tabanlı)")
    p.add_argument("--bitis", type=int, default=1, help="Bitiş noktasının sıra no'su (0 tabanlı)")
    p.add_argument("--kosu", type=int, default=30, help="GA ve BT için bağımsız koşu sayısı")
    p.add_argument("--tohum", type=int, default=0, help="İlk koşunun rastgelelik tohumu")
    p.add_argument("--cikti", default=None,
                   help="Excel çıktı yolu (varsayılan: proje kökünde istatistik_<tarih>.xlsx)")

    ga = p.add_argument_group("Genetik algoritma")
    ga.add_argument("--ga-populasyon", type=int, default=50)
    ga.add_argument("--ga-cocuk", type=int, default=10)
    ga.add_argument("--ga-nesil", type=int, default=500)
    ga.add_argument("--ga-mutasyon", type=float, default=0.01)

    sa = p.add_argument_group("Benzetilmiş tavlama")
    sa.add_argument("--bt-t", type=float, default=1000.0, help="Başlangıç sıcaklığı")
    sa.add_argument("--bt-tmin", type=float, default=0.00001, help="Bitiş sıcaklığı")
    sa.add_argument("--bt-alpha", type=float, default=0.995, help="Soğuma katsayısı")
    sa.add_argument("--bt-ic-dongu", type=int, default=100, help="Her sıcaklıkta denenen komşu sayısı")

    ms = p.add_argument_group("Çok başlangıçlı 2-opt")
    ms.add_argument("--ms-baslangic", type=int, default=50, help="Rastgele başlangıç rotası sayısı")

    p.add_argument("--hk-atla", action="store_true", help="Held-Karp'ı çalıştırma")
    p.add_argument("--esit-butce-atla", action="store_true",
                   help="Eşit bütçeli 2-opt'suz GA koşularını atla (her koşu birkaç saniye sürer)")
    return p.parse_args()


def load_data(path):
    # Data tüm tabloyu ekrana yazdırıyor; çıktı sade kalsın diye susturulur.
    with contextlib.redirect_stdout(io.StringIO()):
        data = Data(path)
    if data.dataset is None:
        sys.exit(f"Veri okunamadı (yalnızca .xlsx, .xls, .csv): {path}")
    return data


def moves_per_pass(n, start, stop):
    """Bir 2-opt turunda denenen hamle sayısı: m(m-1)/2, m = ara nokta sayısı."""
    m = len({*range(n)} - {start, stop})
    return m * (m - 1) // 2


def evaluations(n, start, stop):
    """Sayaçlar sıfırlandığından beri değerlendirilen aday çözüm: oluşturulan rotalar + 2-opt hamleleri."""
    return RouteGA.created + RouteGA.passes_2opt * moves_per_pass(n, start, stop)


def run_ga(data, start, stop, args, seed, local_search=True, generations=None, mutation=None):
    random.seed(seed)
    RouteGA.created = RouteGA.passes_2opt = 0
    t0 = time.perf_counter()
    pop = PopulationGA(
        pop_size=args.ga_populasyon,
        route_size=len(data.dataset),
        number_of_children=args.ga_cocuk,
        distance_matrix=data.distance_matrix,
        mutation_percent=args.ga_mutasyon if mutation is None else mutation,
        start=start,
        stop=stop,
        local_search=local_search,
    )
    found_at = 0
    while pop.current_generation < (generations or args.ga_nesil):
        if pop.iterate_generation():
            found_at = pop.current_generation
    elapsed = time.perf_counter() - t0
    return (list(pop.best_route.sequence), pop.best_distance, elapsed, found_at,
            evaluations(len(data.dataset), start, stop))


def run_multistart(data, start, stop, args, seed):
    """Rastgele rotalara 2-opt'u yerel optimuma kadar (iyileşme kalmayana dek tur tur) uygular.

    Dönüş: en iyi rota, uzunluğu, süre, en iyinin bulunduğu başlangıç no (1 tabanlı) ve
    başlangıç başına ortalama 2-opt turu.
    """
    random.seed(seed)
    RouteGA.created = RouteGA.passes_2opt = 0
    symmetric = bool(np.allclose(data.distance_matrix, np.transpose(data.distance_matrix)))
    t0 = time.perf_counter()
    best_seq, best_dist, found_at, passes = None, float("inf"), 0, 0
    for k in range(1, args.ms_baslangic + 1):
        route = RouteGA(data.distance_matrix, route_size=len(data.dataset), start=start, stop=stop,
                        symmetric=symmetric, local_search=False)
        while True:
            before = route.total_distance
            route.apply_2opt()
            passes += 1
            if route.total_distance >= before - 1e-9:
                break
        if route.total_distance < best_dist - 1e-9:
            best_seq, best_dist, found_at = list(route.sequence), route.total_distance, k
    return (best_seq, best_dist, time.perf_counter() - t0, found_at, passes / args.ms_baslangic,
            evaluations(len(data.dataset), start, stop))


def run_sa(data, start, stop, args, seed):
    random.seed(seed)
    t0 = time.perf_counter()
    sa = PopulationSA(
        route_size=len(data.dataset),
        distance_matrix=data.distance_matrix,
        start=start,
        stop=stop,
        T=args.bt_t,
        T_min=args.bt_tmin,
        alpha=args.bt_alpha,
        inner_iter=args.bt_ic_dongu,
    )
    sa.simulated_annealing()
    elapsed = time.perf_counter() - t0
    evals = 1 + sa.current_generation * args.bt_ic_dongu  # başlangıç rotası + her komşu denemesi
    return list(sa.best_route.sequence), sa.best_distance, elapsed, sa.best_found_at, sa.current_generation, evals


def full_path(sequence, start, stop):
    """Başlangıç ve bitiş eklenmiş, 0 tabanlı tam rota."""
    return [start] + [s - 1 for s in sequence] + [stop]


def route_text(sequence, start, stop, names):
    return " → ".join(names[i] for i in full_path(sequence, start, stop))


def route_duration(sequence, start, stop, data):
    """Rotanın sürüş süresi (dk); veri dosyasında süre matrisi yoksa None."""
    if data.duration_matrix is None:
        return None
    path = full_path(sequence, start, stop)
    return float(sum(data.duration_matrix[path[i]][path[i + 1]] for i in range(len(path) - 1)))


def leg_rows(method, sequence, start, stop, data, names, places):
    rows = []
    path = full_path(sequence, start, stop)
    cumulative = cumulative_min = 0.0
    for order, node in enumerate(path):
        leg = 0.0 if order == 0 else float(data.distance_matrix[path[order - 1]][node])
        cumulative += leg
        row = {
            "Yöntem": method,
            "Sıra": order,
            "Kod": names[node],
            "Yer": places[node],
            "Ara mesafe (km)": round(leg, 2),
            "Kümülatif (km)": round(cumulative, 2),
        }
        if data.duration_matrix is not None:
            leg_min = 0.0 if order == 0 else float(data.duration_matrix[path[order - 1]][node])
            cumulative_min += leg_min
            row["Ara süre (dk)"] = round(leg_min, 1)
            row["Kümülatif süre (dk)"] = round(cumulative_min, 1)
        rows.append(row)
    return rows


def summarize(method, runs, reference):
    distances = [r["dist"] for r in runs]
    gaps = [(d - reference) / reference * 100 for d in distances]
    hits = sum(abs(d - reference) < OPT_TOLERANCE_KM for d in distances)
    return {
        "Yöntem": method,
        "Koşu": len(runs),
        "En iyi (km)": round(min(distances), 2),
        "Ortalama (km)": round(statistics.mean(distances), 2),
        "Std. sapma (km)": round(statistics.stdev(distances), 2) if len(distances) > 1 else 0.0,
        "En kötü (km)": round(max(distances), 2),
        "Medyan (km)": round(statistics.median(distances), 2),
        "Optimuma ulaşma": f"{hits}/{len(runs)}",
        "Ort. sapma (%)": round(statistics.mean(gaps), 2),
        "En kötü sapma (%)": round(max(gaps), 2),
        "Ort. son iyileşme adımı": round(statistics.mean(r["found_at"] for r in runs), 1),
        "Ort. çalışma süresi (sn)": round(statistics.mean(r["time"] for r in runs), 3),
        "Ort. değerlendirme": round(statistics.mean(r["evals"] for r in runs)),
    }


def autosize_columns(writer):
    for sheet in writer.sheets.values():
        for column in sheet.columns:
            width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
            sheet.column_dimensions[column[0].column_letter].width = min(max(10, width + 2), 100)


def main():
    args = parse_args()
    if args.kosu < 1:
        sys.exit("--kosu en az 1 olmalıdır.")

    data = load_data(args.veri)
    n = len(data.dataset)
    start, stop = args.baslangic, args.bitis
    if not (0 <= start < n and 0 <= stop < n):
        sys.exit(f"Başlangıç ve bitiş 0 ile {n - 1} arasında olmalıdır.")

    names = data.dataset["Name"].astype(str).tolist()
    places = (data.dataset["Yer"] if "Yer" in data.dataset else data.dataset["Name"]).astype(str).str.strip().tolist()
    intermediate = len({*range(n)} - {start, stop})

    print(f"Veri: {args.veri} ({n} nokta)")
    print(f"Başlangıç: {names[start]}  Bitiş: {names[stop]}  Koşu: {args.kosu}  İlk tohum: {args.tohum}")

    # Held-Karp: kesin optimum
    hk = None
    if args.hk_atla:
        print("Held-Karp atlandı.")
    elif intermediate > MAX_INTERMEDIATE:
        print(f"Held-Karp atlandı: {intermediate} ara nokta, sınır {MAX_INTERMEDIATE}.")
    else:
        hk = HeldKarpSolver(data.distance_matrix, start, stop)
        hk.solve()
        print(f"Held-Karp optimum: {hk.best_distance:.2f} km ({hk.elapsed_seconds:.2f} sn)")

    # Eşit bütçe: 2-opt'lu GA'da her yeni rota (P başlangıç + nesil başına λ çocuk + ortalama p_m mutasyon)
    # bir kez oluşturulur ve bir tur 2-opt'tan geçer. 2-opt'suz GA'nın nesil sayısı, bu kadar aday
    # çözümü değerlendirecek biçimde seçilir.
    P, lam, G, pm = args.ga_populasyon, args.ga_cocuk, args.ga_nesil, args.ga_mutasyon
    budget = (P + G * (lam + pm)) * (1 + moves_per_pass(n, start, stop))
    eq_variants = [] if args.esit_butce_atla else [
        ("GA (2-opt'suz, eşit bütçe)", pm, round((budget - P) / (lam + pm))),
        ("GA (2-opt'suz, eşit bütçe, p_m = 1)", 1.0, round((budget - P) / (lam + 1.0))),
    ]
    eq_runs = {name: [] for name, _, _ in eq_variants}

    # GA ve BT: bağımsız koşular
    ga_runs, sa_runs, ga0_runs, ms_runs = [], [], [], []
    sa_levels = 0
    ms_passes = []
    for k in range(args.kosu):
        seed = args.tohum + k
        seq, dist, sec, found, ev = run_ga(data, start, stop, args, seed)
        ga_runs.append({"seed": seed, "seq": seq, "dist": dist, "time": sec, "found_at": found, "evals": ev})
        seq, dist, sec, found, sa_levels, ev = run_sa(data, start, stop, args, seed)
        sa_runs.append({"seed": seed, "seq": seq, "dist": dist, "time": sec, "found_at": found, "evals": ev})
        seq, dist, sec, found, ev = run_ga(data, start, stop, args, seed, local_search=False)
        ga0_runs.append({"seed": seed, "seq": seq, "dist": dist, "time": sec, "found_at": found, "evals": ev})
        seq, dist, sec, found, passes, ev = run_multistart(data, start, stop, args, seed)
        ms_runs.append({"seed": seed, "seq": seq, "dist": dist, "time": sec, "found_at": found, "evals": ev})
        ms_passes.append(passes)
        for name, mut, gens in eq_variants:
            seq, dist, sec, found, ev = run_ga(data, start, stop, args, seed, local_search=False,
                                               generations=gens, mutation=mut)
            eq_runs[name].append({"seed": seed, "seq": seq, "dist": dist, "time": sec, "found_at": found, "evals": ev})
        eq_text = "".join(f"   {name.split(', ', 1)[1][:-1]} {runs[-1]['dist']:8.2f}" for name, runs in eq_runs.items())
        print(f"Koşu {k + 1:>3}/{args.kosu}  GA {ga_runs[-1]['dist']:8.2f} km ({ga_runs[-1]['time']:.2f} sn)"
              f"   BT {sa_runs[-1]['dist']:8.2f} km ({sa_runs[-1]['time']:.2f} sn)"
              f"   GA-2opt'suz {ga0_runs[-1]['dist']:8.2f}   ÇB-2opt {ms_runs[-1]['dist']:8.2f}{eq_text}")

    # Sapma referansı: Held-Karp optimumu, yoksa bulunan en iyi rota
    if hk is not None:
        reference, reference_label = hk.best_distance, "Held-Karp optimumu"
    else:
        reference = min(r["dist"] for r in ga_runs + sa_runs + ga0_runs + ms_runs + sum(eq_runs.values(), []))
        reference_label = "bulunan en iyi rota (optimum kanıtlanmadı)"

    summary = [
        summarize("Genetik Algoritma", ga_runs, reference),
        summarize("Benzetilmiş Tavlama", sa_runs, reference),
        summarize("GA (2-opt'suz)", ga0_runs, reference),
        summarize("Çok başlangıçlı 2-opt", ms_runs, reference),
        *[summarize(name, runs, reference) for name, runs in eq_runs.items()],
    ]
    if hk is not None:
        summary.append({
            "Yöntem": "Held-Karp (kesin)",
            "Koşu": 1,
            "En iyi (km)": round(hk.best_distance, 2),
            "Ortalama (km)": round(hk.best_distance, 2),
            "Std. sapma (km)": 0.0,
            "En kötü (km)": round(hk.best_distance, 2),
            "Medyan (km)": round(hk.best_distance, 2),
            "Optimuma ulaşma": "1/1",
            "Ort. sapma (%)": 0.0,
            "En kötü sapma (%)": 0.0,
            "Ort. son iyileşme adımı": "-",
            "Ort. çalışma süresi (sn)": round(hk.elapsed_seconds, 3),
            "Ort. değerlendirme": "-",
        })
    summary_df = pd.DataFrame(summary)

    run_rows = []
    for method, step_name, runs in (("Genetik Algoritma", "nesil", ga_runs),
                                    ("Benzetilmiş Tavlama", "sıcaklık adımı", sa_runs),
                                    ("GA (2-opt'suz)", "nesil", ga0_runs),
                                    ("Çok başlangıçlı 2-opt", "başlangıç", ms_runs),
                                    *[(name, "nesil", runs) for name, runs in eq_runs.items()]):
        for k, r in enumerate(runs, start=1):
            run_rows.append({
                "Yöntem": method,
                "Koşu": k,
                "Tohum": r["seed"],
                "Mesafe (km)": round(r["dist"], 2),
                "Sapma (%)": round((r["dist"] - reference) / reference * 100, 2),
                "Optimum": "Evet" if abs(r["dist"] - reference) < OPT_TOLERANCE_KM else "Hayır",
                "Çalışma süresi (sn)": round(r["time"], 3),
                "Sürüş süresi (dk)": (round(route_duration(r["seq"], start, stop, data), 1)
                                      if data.duration_matrix is not None else None),
                "Son iyileşme adımı": r["found_at"],
                "Değerlendirme": r["evals"],
                "Adım türü": step_name,
                "Rota": route_text(r["seq"], start, stop, names),
            })

    legs = []
    if hk is not None:
        legs += leg_rows("Held-Karp (optimum)", hk.best_route.sequence, start, stop, data, names, places)
    for method, runs in (("Genetik Algoritma (en iyi koşu)", ga_runs),
                         ("Benzetilmiş Tavlama (en iyi koşu)", sa_runs)):
        best = min(runs, key=lambda r: r["dist"])
        legs += leg_rows(method, best["seq"], start, stop, data, names, places)

    params = [
        ("Tarih", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Veri dosyası", os.path.abspath(args.veri)),
        ("Nokta sayısı", n),
        ("Başlangıç", f"{names[start]} - {places[start]}"),
        ("Bitiş", f"{names[stop]} - {places[stop]}"),
        ("Mesafe", data.distance_source),
        ("Koşu sayısı", args.kosu),
        ("Tohumlar", f"{args.tohum} … {args.tohum + args.kosu - 1}"),
        ("Sapma referansı", reference_label),
        ("Referans mesafe (km)", round(reference, 2)),
        ("GA popülasyon", args.ga_populasyon),
        ("GA çocuk sayısı (nesil başına)", args.ga_cocuk),
        ("GA nesil sayısı", args.ga_nesil),
        ("GA mutasyon oranı", args.ga_mutasyon),
        ("GA notu", "Her yeni bireye bir tur 2-opt yerel arama uygulanır (hibrit GA)"),
        ("BT başlangıç sıcaklığı (T)", args.bt_t),
        ("BT bitiş sıcaklığı (T_min)", args.bt_tmin),
        ("BT soğuma katsayısı (alpha)", args.bt_alpha),
        ("BT iç döngü (L)", args.bt_ic_dongu),
        ("BT sıcaklık adımı sayısı", sa_levels),
        ("BT toplam deneme sayısı", sa_levels * args.bt_ic_dongu),
        ("BT komşuluk", "Rastgele parça ters çevirme (2-opt hamlesi)"),
        ("GA (2-opt'suz)", "GA ile aynı parametreler; yeni rotalara 2-opt uygulanmaz"),
        ("Çok başlangıçlı 2-opt başlangıç sayısı", args.ms_baslangic),
        ("Çok başlangıçlı 2-opt: başlangıç başına ort. 2-opt turu", round(statistics.mean(ms_passes), 2)),
        ("2-opt turu başına denenen hamle", moves_per_pass(n, start, stop)),
        ("Eşit bütçe: 2-opt'lu GA'nın beklenen değerlendirme sayısı", round(budget)),
        *[(f"{name}: nesil sayısı", gens) for name, _, gens in eq_variants],
        ("Python", platform.python_version()),
        ("İşlemci", platform.processor() or platform.machine()),
    ]
    if hk is not None and data.duration_matrix is not None:
        params.insert(10, ("Optimum rotanın sürüş süresi (dk)",
                           round(route_duration(hk.best_route.sequence, start, stop, data), 1)))
    params_df = pd.DataFrame(params, columns=["Parametre", "Değer"])

    output = args.cikti or os.path.join(
        PROJECT_DIR, f"istatistik_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="Özet", index=False)
        pd.DataFrame(run_rows).to_excel(writer, sheet_name="Koşular", index=False)
        pd.DataFrame(legs).to_excel(writer, sheet_name="Güzergâh", index=False)
        params_df.to_excel(writer, sheet_name="Parametreler", index=False)
        autosize_columns(writer)

    print()
    print(f"Sapma referansı: {reference_label} = {reference:.2f} km")
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(summary_df.drop(columns=["Medyan (km)", "En kötü sapma (%)"]).to_string(index=False))
    print(f"\nExcel: {output}")


if __name__ == "__main__":
    main()
