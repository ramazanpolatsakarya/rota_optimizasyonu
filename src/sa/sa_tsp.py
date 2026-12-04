from base.BaseTSP import BaseTSP
from sa.population import PopulationSA
from PyQt6.QtCore import pyqtSignal as Signal


class SA_TSP(BaseTSP):
    population = None
    max_generation = 0

    result = Signal(PopulationSA)

    def __init__(self, data_path):
        super().__init__(data_path)

    def set_problem(self, start, stop, T, T_min, alpha, inner_iter, max_generation=None):
        self.max_generation = max_generation
        self.route_size = len(self.data.dataset)
        self.start = start
        self.stop = stop

        self.population = PopulationSA(
            max_generation=self.max_generation,
            route_size=self.route_size,
            distance_matrix=self.data.distance_matrix,
            start=self.start,
            stop=self.stop,
            T=T,
            T_min=T_min,
            alpha=alpha,
            inner_iter=inner_iter,
        )

    def start_sa_thread(self):
        # Tavlama best_route/best_distance alanlarını günceller; sonuç bunlarla gönderilir.
        self.population.simulated_annealing()
        self.result.emit(self.population)

    def start_sa(self, fn):
        self.population.simulated_annealing()
        fn(self.population)
