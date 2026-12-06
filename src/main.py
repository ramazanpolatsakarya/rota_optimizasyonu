import sys
import os
import io
import time
import pandas as pd
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtWebEngineWidgets import QWebEngineView
from base.BaseTSP import BaseTSP
from ui.Ui_MainWindow import Ui_MainWindow
from ga.population import PopulationGA
from ga.route import RouteGA
from Worker import  Worker
import ga.ga_tsp as ga_tsp
import sa.sa_tsp as sa_tsp
import hk.hk_tsp as hk_tsp
from hk.held_karp import MAX_INTERMEDIATE
from PyQt6.QtCore import pyqtSignal as Signal, pyqtSlot as Slot

sys.path.append(os.path.abspath("."))
default_dir = "./src/"


class MainWindow(Ui_MainWindow, QMainWindow):
    tsp = None
    running = False
    last_best_distance = -1
    magic_button_case_ga = "Start"
    magic_button_case_sa = "Start"

    
    def __init__(self, *args, obj=None, **kwargs):
        super(MainWindow, self).__init__(*args, **kwargs)
        self.setupUi(self)
        self.extend_ui()

        self.setWindowTitle("Rota Optimizasyonu")

        
        self.webView = QWebEngineView(self)
        self.webView.showFullScreen()
        self.vbox.addWidget(self.webView)
        
        self.btn_start_ga.setEnabled(False)
        self.btn_start_sa.setEnabled(False)
        self.btn_start_hk.setEnabled(False)


        self.btn_export.setEnabled(False)

        self.btn_import.clicked.connect(self.import_data)
        self.btn_start_ga.clicked.connect(self.start_btn_ga)
        self.btn_start_sa.clicked.connect(self.start_btn_sa)
        self.btn_start_hk.clicked.connect(self.start_hk)
        self.btn_export.clicked.connect(self.save_results)

        self.cmbYontem.currentIndexChanged.connect(self.yontem_changed)
        # "Yöntem" listesi ile yöntem sekmeleri aynı sırada (GA, BT, Held-Karp); biri değişince diğeri izler.
        self.tabWidget_3.currentChanged.connect(self.cmbYontem.setCurrentIndex)
        # self.timer = QTimer()
        # self.timer.timeout.connect(self.auto_draw)

    def extend_ui(self):
        """Ui_MainWindow'a eklemeler. pyuic6 ile yeniden üretilince kaybolmasın diye burada."""
        # BT: her sıcaklıkta denenecek komşu çözüm sayısı
        self.txt_inner_iter_value = QLineEdit("100", parent=self.layoutWidget_4)
        self.formLayout_5.insertRow(3, "İç döngü (L)", self.txt_inner_iter_value)
        self.layoutWidget_4.resize(self.layoutWidget_4.width(), 165)

        # Held-Karp (kesin çözüm) sekmesi
        hk_tab = QWidget()
        hk_layout = QVBoxLayout(hk_tab)
        hk_info = QLabel(f"Kesin (optimum) rota. En fazla {MAX_INTERMEDIATE} ara nokta.")
        hk_info.setWordWrap(True)
        hk_layout.addWidget(hk_info)
        self.btn_start_hk = QPushButton("Başlat")
        hk_layout.addWidget(self.btn_start_hk)
        hk_layout.addStretch(1)
        self.tabWidget_3.addTab(hk_tab, "Held-Karp (Kesin)")

        # Sonuçlar: rotanın OSRM'den alınan karayolu uzunluğu ve sürüş süresi
        self.lbl_road_value = QLabel("", parent=self.layoutWidget)
        self.formLayout_2.insertRow(2, "Karayolu", self.lbl_road_value)
        self.layoutWidget.resize(self.layoutWidget.width(), 130)

        # BT soğuma T_min'e inene kadar sürer; bu iki alan yalnızca GA'yı etkiler.
        self.label_4.setText("Maksimum Döngü (GA)")
        self.label_5.setText("Populasyon Sayısı (GA)")
        self.cmbYontem.setItemText(2, "Held-Karp (Kesin)")
        self.btn_start_ga.setText("Başlat")
        self.btn_start_sa.setText("Başlat")

    def closeEvent(self, event):
        # Ask for confirmation before closing
        confirmation = QMessageBox.question(self, "Kapat", "Pencereyi kapatmak istediğinize emin misiniz?",
                                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)

        if confirmation == QMessageBox.StandardButton.Yes:
            
            event.accept()  # Close the app
        else:
            event.ignore() 


    def closeThreat(self, worker_thread: QThread):
        try:
            if worker_thread.isRunning():
                worker_thread.quit()
                worker_thread.wait()
        except Exception as ex:
            print('Exception :', ex)

        try: 
            print('thread.isRunning() after quit :', worker_thread.isRunning())
                
        except:
            print('quitted')
    
    
    def yontem_changed(self):
        print("yontem_changed")
        self.tabWidget_3.setCurrentIndex(self.cmbYontem.currentIndex())
       
            

  
    def import_data(self):
        options = QFileDialog.Option(QFileDialog.Option.DontUseNativeDialog)
        self.fileName, _ = QFileDialog.getOpenFileName(
            None,
            "Import Data File",
            default_dir,
            "Excel Files (*.xlsx)",
            options=options,
        )
        # sadece haritada gösterebilsin diye ekledim.
        self.tsp = BaseTSP(
                data_path=self.fileName,
            )
        
        
        self.import_data_thread()
        self.draw_locations()


        # self.save_settings()
        # worker = Worker(self.import_data_thread)
        # worker.signals.started.connect(self.save_settings)
        # worker.signals.finished.connect(self.draw_locations)
        # self.threads.start(worker)
        
    def print_output(self, s):
        print("print_output")
        print(s)
    def thread_complete(self):
        print("THREAD COMPLETE!")
    def import_data_thread(self):
        print("import_data_thread")
        try:

            self.lbl_locations_value.setText(str(len(self.tsp.data.dataset)))
            # self.tsp.outSignalList.connect(self.resultIterationList)
            # self.tsp.outSignalInt.connect(self.resultIteration)
            # self.tsp.outSignalDistance.connect(self.resultIterationDistance)
            
            # Activate parameter controls
            # self.txt_maxgeneration_value.setEnabled(True)
            # self.txt_pop_size_value.setEnabled(True)
            # self.txt_childrensize_value.setEnabled(True)
            # self.txt_mutationpercent_value.setEnabled(True)

            self.txt_maxgeneration_value.setText("500")
            self.txt_pop_size_value.setText("50")
            self.txt_childrensize_value.setText("10")
            self.txt_mutationpercent_value.setText("0.01")

            self.btn_start_ga.setEnabled(True)
            self.btn_start_sa.setEnabled(True)
            self.btn_start_hk.setEnabled(True)
            self.btn_export.setEnabled(True)

            self.last_best_distance = -1
            self.lbl_distance_value.setText("")
            self.lbl_road_value.setText("")
            self.lbl_generation_value.setText("")



        except Exception as ex:
            pass

    def save_settings(self):
        try:
            print("save_settings")
            maxgeneration = int(self.txt_maxgeneration_value.text())
            pop_size = int(self.txt_pop_size_value.text())
            childrensize = int(self.txt_childrensize_value.text())
            start = int(self.edtBaslangic.text())
            stop = int(self.edtBitis.text())

            if type(self.tsp) == sa_tsp.SA_TSP:
                t= float(self.txt_t_value.text())
                t_min = float(self.txt_t_min_value.text())
                alpha = float(self.txt_alpha_value.text())
                inner_iter = int(self.txt_inner_iter_value.text())
                # BT T_min'e kadar soğur; "Maksimum Döngü" soğumayı erken keseceği için verilmez.
                self.tsp.set_problem(
                    start = start,
                    stop = stop,
                    T = t,
                    T_min = t_min,
                    alpha = alpha,
                    inner_iter = inner_iter
                )
            elif type(self.tsp) == hk_tsp.HK_TSP:
                self.tsp.set_problem(start = start, stop = stop)
            elif type(self.tsp) == ga_tsp.GA_TSP:
                
                mutationpercent = float(self.txt_mutationpercent_value.text())
                self.tsp.set_problem(
                    pop_size=pop_size,
                    number_of_children=childrensize,
                    max_generation=maxgeneration,
                    mutation_percent=mutationpercent,
                    start = start,
                    stop = stop
                )
                

            self.btn_start_sa.setEnabled(True)
            self.btn_start_ga.setEnabled(True)
            self.btn_start_hk.setEnabled(True)

            # Deactivate parameter controls
            # self.txt_maxgeneration_value.setEnabled(False)
            # self.txt_pop_size_value.setEnabled(False)
            # self.txt_childrensize_value.setEnabled(False)
            # self.txt_mutationpercent_value.setEnabled(False)

            self.lbl_generation_value.setText("")
            self.lbl_distance_value.setText("")
            self.lbl_road_value.setText("")
            self.btn_export.setEnabled(True)
            return True

        except Exception as ex:
            show_alert(f"Ayarlar geçersiz: {ex}")
            return False

    def start_btn_ga(self):
        if self.magic_button_case_ga == "Start":
            if not self.start_ga():
                return
            self.magic_button_case_ga = "Stop"
            self.btn_start_ga.setText("Durdur")
        elif self.magic_button_case_ga == "Stop":
            self.stop()
            self.magic_button_case_ga = "Start"
            self.btn_start_ga.setText("Başlat")
        else:
            pass
        
    def start_btn_sa(self):
        if self.magic_button_case_sa == "Start":
            if not self.start_sa():
                return
            self.magic_button_case_sa = "Stop"
            self.btn_start_sa.setText("Durdur")
        elif self.magic_button_case_sa == "Stop":
            self.stop()
            self.magic_button_case_sa = "Start"
            self.btn_start_sa.setText("Başlat")
        else:
            pass
    
    def start(self):
        self.running = True
        self.refresh_drawing = True
           

    def stop(self):
        self.running = False
        self.refresh_drawing = False
        

    def start_ga(self):
        print("start_ga")

        self.start()
        
        self.btn_start_ga.setText("Durdur")
        
        
        self.tsp = ga_tsp.GA_TSP(
                data_path=self.fileName,
            )

        if not self.save_settings():
            self.stop()
            self.btn_start_ga.setText("Başlat")
            return False

        # self.tsp.start_ga(self.progress_ga)
        
        
        
        self.worker_thread = QThread()
        self.tsp.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.start_ga_thread)
        self.worker_thread.finished.connect(self.stop_ga_thread)
        self.tsp.result.connect(self.progress_)
        self.worker_thread.start()
        return True


        
    def start_sa(self):
        print("start_sa")

        self.start()
        
        self.btn_start_sa.setText("Durdur")
        
        
        self.tsp = sa_tsp.SA_TSP(
                data_path=self.fileName,
            )
        if not self.save_settings():
            self.stop()
            self.btn_start_sa.setText("Başlat")
            return False

        # self.tsp.start_sa(self.progress_ga)
        

           
        
        self.worker_thread = QThread()
        self.tsp.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.start_sa_thread)
        self.worker_thread.finished.connect(self.stop_sa_thread)
        self.tsp.result.connect(self.progress_)
        self.worker_thread.start()
        return True

    def start_hk(self):
        print("start_hk")

        self.tsp = hk_tsp.HK_TSP(
                data_path=self.fileName,
            )
        if not self.save_settings():
            return

        self.btn_start_hk.setEnabled(False)

        self.worker_thread = QThread()
        self.tsp.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.start_hk_thread)
        self.worker_thread.finished.connect(self.stop_hk_thread)
        self.tsp.result.connect(self.progress_)
        self.worker_thread.start()



           
    def start_ga_thread(self):
        print("start_ga_thread")
        self.tsp.start_ga_thread()
  
  
    def stop_ga_thread(self):
        print("stop_ga_thread")
        self.btn_start_ga.setText("Başlat")


    def start_sa_thread(self):
        print("start_sa_thread")
        self.tsp.start_sa_thread()
  
  
    def stop_sa_thread(self):
        print("stop_sa_thread")
        self.btn_start_sa.setText("Başlat")


    def start_hk_thread(self):
        print("start_hk_thread")
        self.tsp.start_hk_thread()


    def stop_hk_thread(self):
        print("stop_hk_thread")
        self.btn_start_hk.setEnabled(True)

        
    def progress_(self, population : PopulationGA):
        # time.sleep(1)
        print(population.best_route)
        # Sayaç yönteme göre farklı şey sayar: GA'da nesil, BT'de sıcaklık adımı, Held-Karp'ta alt küme.
        self.label_7.setText({ga_tsp.GA_TSP: "Nesil", sa_tsp.SA_TSP: "Sıcaklık adımı",
                              hk_tsp.HK_TSP: "Alt küme"}.get(type(self.tsp), "Adım"))
        self.lbl_generation_value.setText(str(population.current_generation))
        kind = "karayolu" if self.tsp.data.distance_source.startswith("Karayolu") else "kuş uçuşu"
        self.lbl_distance_value.setText(f"{population.best_distance:.2f} km ({kind})")
        self.lbl_route_value.setText(str(population.best_route.sequence))
        self.draw_route(population.best_route.sequence)
        road = self.tsp.road_route
        self.lbl_road_value.setText(
            f"{road['distance_km']:.2f} km, {road['duration_min']:.0f} min" if road else "alınamadı (bağlantı yok)")
        self.closeThreat(self.worker_thread)
   




    def draw_locations(self):
        
        m = self.tsp.draw_locations()
        data = io.BytesIO()
        m.save(data, close_file=False)
        self.webView.setHtml(data.getvalue().decode())
        
        
        
        # m.save("map.html", close_file=False)
        # self.webView.setUrl(QUrl.fromLocalFile("map.html"))        
        # self.webView.setHtml(open("map.html").read())
        

    def draw_route(self,sequence:list ):
        # if self.threadpool.State() ==  self.threadpool.Running:
        
        seq = sequence.copy()
        
        seq.insert(0, self.tsp.start +1)
        seq.append(self.tsp.stop + 1)
        
        m = self.tsp.draw_route(seq)
        data = io.BytesIO()
        m.save(data, close_file=False)
        self.webView.setHtml(data.getvalue().decode())
        
        # m.save("maproute.html", close_file=False)
        # self.webView.setUrl(QUrl.fromLocalFile("map.html"))


    def save_results(self):
        # Rota dizisi yalnızca ara noktaları (1 tabanlı) içerir; satırlar başlangıç, ara noktalar ve
        # bitiş sırasıyla dizilir. Held-Karp rotası başlangıç/bitişi tutmadığı için arayüzdekiler kullanılır.
        route = self.tsp.population.best_route
        start = getattr(route, "start", None)
        stop = getattr(route, "stop", None)
        start = int(self.edtBaslangic.text()) if start is None else start
        stop = int(self.edtBitis.text()) if stop is None else stop
        path = [start] + [s - 1 for s in route.sequence] + [stop]
        results_df = self.tsp.data.dataset.iloc[path].reset_index(drop=True)
        results_df.insert(0, "Sıra", range(1, len(path) + 1))

        default_file = f"{default_dir}/best_route.xlsx"
        options = QFileDialog.Option(QFileDialog.Option.DontUseNativeDialog)
        # options = QFileDialog.Option()
        # options |= QFileDialog..DontUseNativeDialog
        fileName, _ = QFileDialog.getSaveFileName(
            self, "Rotayı Kaydet", default_file, "Excel dosyası (*.xlsx)", options=options
        )
        if fileName:
            results_df.to_excel(fileName, index=False)
            show_alert("Rota kaydedildi.")

    # Moves to center
    def center(self):
        qr = self.frameGeometry()
        cp = QGuiApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())


def show_alert(text):
    alert = QMessageBox()
    alert.setText(text)
    alert.exec()


app = QApplication(sys.argv)
window = MainWindow()
window.show()
sys.exit(app.exec())
