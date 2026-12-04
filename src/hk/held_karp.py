"""Held-Karp dinamik programlama ile kesin (optimum) rota.

Held, M. ve Karp, R. M. (1962). A dynamic programming approach to sequencing
problems. Journal of the Society for Industrial and Applied Mathematics, 10(1), 196-210.

Başlangıç ve bitiş noktası sabit açık yol (start != stop) ya da başlangıca dönen
kapalı tur (start == stop) için en kısa rotayı garanti eder. Zaman O(2^m * m^2),
bellek O(2^m * m); m = ara nokta sayısı. Asimetrik matrislerde de doğrudur.
"""

import time

import numpy as np

# m = 20 ara nokta için dp tablosu yaklaşık 170 MB'tır.
MAX_INTERMEDIATE = 20


class RouteHK():
    """GA/BT rotalarıyla aynı biçim: başlangıç ve bitiş hariç 1 tabanlı numaralar."""

    def __init__(self, sequence, total_distance):
        self.sequence = sequence
        self.total_distance = total_distance


class HeldKarpSolver():
    def __init__(self, distance_matrix, start, stop):
        self.distance_matrix = np.asarray(distance_matrix, dtype=float)
        n = len(self.distance_matrix)

        if not (0 <= start < n and 0 <= stop < n):
            raise ValueError(f"Başlangıç ve bitiş 0 ile {n - 1} arasında olmalıdır.")

        self.start = start
        self.stop = stop
        self.nodes = [i for i in range(n) if i != start and i != stop]

        if len(self.nodes) > MAX_INTERMEDIATE:
            raise ValueError(
                f"Held-Karp en fazla {MAX_INTERMEDIATE} ara nokta için çalıştırılır "
                f"(verilen: {len(self.nodes)})."
            )

        self.best_route = None
        self.best_distance = None
        self.current_generation = 0  # incelenen alt küme sayısı
        self.elapsed_seconds = 0.0

    def solve(self):
        t0 = time.perf_counter()
        d = self.distance_matrix
        nodes = self.nodes
        m = len(nodes)

        if m == 0:
            self.best_route = RouteHK([], float(d[self.start, self.stop]))
            self.best_distance = self.best_route.total_distance
            self.elapsed_seconds = time.perf_counter() - t0
            return self.best_route, self.best_distance

        sub = d[np.ix_(nodes, nodes)]           # ara noktalar arası
        from_start = d[self.start, nodes]       # başlangıç -> ara nokta
        to_stop = d[nodes, self.stop]           # ara nokta -> bitiş

        full = (1 << m) - 1
        k_all = np.arange(m)
        bits = 1 << k_all

        # dp[S, k]: başlangıçtan çıkıp S kümesini gezen ve k'da biten en kısa yol.
        dp = np.full((full + 1, m), np.inf)
        parent = np.full((full + 1, m), -1, dtype=np.int8)
        dp[bits, k_all] = from_start

        for S in range(1, full):
            # S'nin dışındaki dp değerleri sonsuz olduğu için argmin yalnızca S içinden seçer.
            cand = dp[S][:, None] + sub         # cand[j, k] = dp[S, j] + d[j, k]
            j_best = cand.argmin(axis=0)
            free = (S & bits) == 0
            ks = k_all[free]
            # (S ∪ {k}, k) durumuna yalnızca S'den ulaşılır; karşılaştırma gerekmez.
            targets = S | bits[free]
            dp[targets, ks] = cand[j_best[free], ks]
            parent[targets, ks] = j_best[free]

        totals = dp[full] + to_stop
        k = int(totals.argmin())

        # Son noktadan geriye doğru rotayı kur.
        path = []
        S = full
        while k != -1:
            path.append(nodes[k])
            prev = int(parent[S, k])
            S ^= 1 << k
            k = prev
        path.reverse()

        sequence = [i + 1 for i in path]
        legs = [self.start] + path + [self.stop]
        total = float(sum(d[legs[i], legs[i + 1]] for i in range(len(legs) - 1)))

        self.best_route = RouteHK(sequence, total)
        self.best_distance = total
        self.current_generation = full + 1
        self.elapsed_seconds = time.perf_counter() - t0
        return self.best_route, self.best_distance
