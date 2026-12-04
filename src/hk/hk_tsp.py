from base.BaseTSP import BaseTSP
from hk.held_karp import HeldKarpSolver
from PyQt6.QtCore import pyqtSignal as Signal


class HK_TSP(BaseTSP):
    population = None  # main.py sonuçları population üzerinden okur

    result = Signal(HeldKarpSolver)

    def __init__(self, data_path):
        super().__init__(data_path)

    def set_problem(self, start, stop):
        self.route_size = len(self.data.dataset)
        self.start = start
        self.stop = stop
        self.population = HeldKarpSolver(self.data.distance_matrix, start, stop)

    def start_hk_thread(self):
        self.population.solve()
        self.result.emit(self.population)

    def start_hk(self, fn):
        self.population.solve()
        fn(self.population)
