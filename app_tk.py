import tkinter as tk
from tkinter import ttk, messagebox, Toplevel
import numpy as np
import pandas as pd
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from transport_sim import ScenarioParams, run_monte_carlo, summarize_results

ARCHIVO_HISTORIAL = "historial_simulaciones.csv"

DEFAULT_COSTS = [
    [5, 2, 7, 3],
    [3, 6, 6, 1],
    [6, 1, 2, 4],
    [4, 3, 6, 6],
]

DEFAULT_SUPPLY_MU = [80, 30, 60, 45]
DEFAULT_SUPPLY_SIG = [1, 1, 1, 1]
DEFAULT_DEMAND_MU = [70, 40, 70, 35]
DEFAULT_DEMAND_SIG = [1, 1, 1, 1]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Simulación de Transporte - Método de Vogel (ENEE)")
        self.geometry("1200x800")
        self.configure(bg="#f0f0f0")
        
        # Hacer la ventana responsiva
        self.minsize(1000, 700)

        # Estilo
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Title.TLabel', font=('Arial', 11, 'bold'), background="#f0f0f0")
        style.configure('Header.TLabelframe.Label', font=('Arial', 10, 'bold'))
        style.configure('Action.TButton', font=('Arial', 9, 'bold'), padding=8)

        self.modo_balanceo = tk.StringVar(value="dummy")
        self.n_corridas_var = tk.IntVar(value=500)
        self.semilla_var = tk.IntVar(value=123)

        self._build_header()
        self._build_parametros()
        self._build_tabla_costos()
        self._build_botones()
        self._build_resultados()

        self.df_ultima = None
        self.params_ultima = None

    def _build_header(self):
        """Construye el encabezado principal"""
        frame = tk.Frame(self, bg="#2c3e50", height=50)
        frame.pack(fill="x", padx=0, pady=0)
        frame.pack_propagate(False)

        title = tk.Label(frame, text="SISTEMA DE SIMULACIÓN - DISTRIBUCIÓN DE ENERGÍA ELÉCTRICA",
                        font=("Arial", 13, "bold"), fg="white", bg="#2c3e50")
        title.pack(pady=8)

        subtitle = tk.Label(frame, text="Método de Vogel (Penalizaciones) - ENEE Honduras",
                           font=("Arial", 8), fg="#ecf0f1", bg="#2c3e50")
        subtitle.pack()

    def _build_parametros(self):
        """Construye la sección de parámetros con mejor diseño"""
        container = tk.Frame(self, bg="#f0f0f0")
        container.pack(fill="x", padx=10, pady=5)

        # Frame izquierdo: Oferta (Centrales)
        frame_oferta = ttk.LabelFrame(container, text="Centrales Electricas - Oferta", 
                                      style='Header.TLabelframe')
        frame_oferta.grid(row=0, column=0, padx=3, pady=3, sticky="nsew")

        # Headers
        tk.Label(frame_oferta, text="Central", font=("Arial", 8, "bold"), 
                bg="white", relief="solid", borderwidth=1, width=10).grid(row=0, column=0, padx=1, pady=1)
        for i in range(4):
            tk.Label(frame_oferta, text=f"Central {i+1}", font=("Arial", 8, "bold"),
                    bg="#3498db", fg="white", relief="solid", borderwidth=1, width=10).grid(
                    row=0, column=i+1, padx=1, pady=1)

        # Capacidad μ (millones Kw)
        tk.Label(frame_oferta, text="Capacidad μ\n(Mill. Kw)", font=("Arial", 7),
                bg="#ecf0f1", relief="solid", borderwidth=1, width=10).grid(
                row=1, column=0, padx=1, pady=1, sticky="ew")
        self.entradas_supply_mu = []
        for i, mu in enumerate(DEFAULT_SUPPLY_MU):
            e = ttk.Entry(frame_oferta, width=9, font=("Arial", 8), justify="center")
            e.insert(0, str(mu))
            e.grid(row=1, column=1+i, padx=1, pady=1)
            self.entradas_supply_mu.append(e)

        # Desviación σ
        tk.Label(frame_oferta, text="Desviación σ", font=("Arial", 7),
                bg="#ecf0f1", relief="solid", borderwidth=1, width=10).grid(
                row=2, column=0, padx=1, pady=1, sticky="ew")
        self.entradas_supply_sig = []
        for i, s in enumerate(DEFAULT_SUPPLY_SIG):
            e = ttk.Entry(frame_oferta, width=9, font=("Arial", 8), justify="center")
            e.insert(0, str(s))
            e.grid(row=2, column=1+i, padx=1, pady=1)
            self.entradas_supply_sig.append(e)

        # Frame derecho: Demanda (Ciudades)
        frame_demanda = ttk.LabelFrame(container, text="Ciudades - Demanda", 
                                       style='Header.TLabelframe')
        frame_demanda.grid(row=0, column=1, padx=3, pady=3, sticky="nsew")

        # Headers
        tk.Label(frame_demanda, text="Ciudad", font=("Arial", 8, "bold"),
                bg="white", relief="solid", borderwidth=1, width=10).grid(row=0, column=0, padx=1, pady=1)
        ciudades = ["A", "B", "C", "D"]
        for j, ciudad in enumerate(ciudades):
            tk.Label(frame_demanda, text=f"Ciudad {ciudad}", font=("Arial", 8, "bold"),
                    bg="#e74c3c", fg="white", relief="solid", borderwidth=1, width=10).grid(
                    row=0, column=j+1, padx=1, pady=1)

        # Demanda μ (millones Kw)
        tk.Label(frame_demanda, text="Demanda μ\n(Mill. Kw)", font=("Arial", 7),
                bg="#ecf0f1", relief="solid", borderwidth=1, width=10).grid(
                row=1, column=0, padx=1, pady=1, sticky="ew")
        self.entradas_demand_mu = []
        for j, mu in enumerate(DEFAULT_DEMAND_MU):
            e = ttk.Entry(frame_demanda, width=9, font=("Arial", 8), justify="center")
            e.insert(0, str(mu))
            e.grid(row=1, column=1+j, padx=1, pady=1)
            self.entradas_demand_mu.append(e)

        # Desviación σ
        tk.Label(frame_demanda, text="Desviación σ", font=("Arial", 7),
                bg="#ecf0f1", relief="solid", borderwidth=1, width=10).grid(
                row=2, column=0, padx=1, pady=1, sticky="ew")
        self.entradas_demand_sig = []
        for j, s in enumerate(DEFAULT_DEMAND_SIG):
            e = ttk.Entry(frame_demanda, width=9, font=("Arial", 8), justify="center")
            e.insert(0, str(s))
            e.grid(row=2, column=1+j, padx=1, pady=1)
            self.entradas_demand_sig.append(e)

        # Frame de configuración
        frame_config = ttk.LabelFrame(container, text="Configuración",
                                      style='Header.TLabelframe')
        frame_config.grid(row=0, column=2, padx=3, pady=3, sticky="nsew")

        tk.Label(frame_config, text="Corridas:", font=("Arial", 8)).grid(
            row=0, column=0, padx=3, pady=3, sticky="w")
        ttk.Entry(frame_config, textvariable=self.n_corridas_var, width=10,
                 font=("Arial", 8), justify="center").grid(row=0, column=1, padx=3, pady=3)

        tk.Label(frame_config, text="Semilla:", font=("Arial", 8)).grid(
            row=1, column=0, padx=3, pady=3, sticky="w")
        ttk.Entry(frame_config, textvariable=self.semilla_var, width=10,
                 font=("Arial", 8), justify="center").grid(row=1, column=1, padx=3, pady=3)

        tk.Label(frame_config, text="Balance:", font=("Arial", 8)).grid(
            row=2, column=0, padx=3, pady=3, sticky="w")
        frame_radio = tk.Frame(frame_config, bg="white")
        frame_radio.grid(row=2, column=1, padx=3, pady=3, sticky="w")
        ttk.Radiobutton(frame_radio, text="Dummy", variable=self.modo_balanceo,
                       value="dummy").pack(anchor="w")
        ttk.Radiobutton(frame_radio, text="Escalar", variable=self.modo_balanceo,
                       value="scale").pack(anchor="w")

        container.columnconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)
        container.columnconfigure(2, weight=1)

    def _build_tabla_costos(self):
        """Construye la matriz de costos mejorada"""
        frame = ttk.LabelFrame(self, text="Matriz de Costos de Transporte ($/millón Kw)",
                              style='Header.TLabelframe')
        frame.pack(fill="x", padx=10, pady=5)

        # Headers de columnas
        tk.Label(frame, text="", bg="white", width=8).grid(row=0, column=0, padx=1, pady=1)
        ciudades = ["A", "B", "C", "D"]
        for j, ciudad in enumerate(ciudades):
            tk.Label(frame, text=f"Ciudad {ciudad}", font=("Arial", 8, "bold"),
                    bg="#e74c3c", fg="white", relief="solid", borderwidth=1, width=10).grid(
                    row=0, column=j+1, padx=1, pady=1)

        # Filas de centrales con costos
        self.entradas_costos = []
        for i in range(4):
            tk.Label(frame, text=f"Central {i+1}", font=("Arial", 8, "bold"),
                    bg="#3498db", fg="white", relief="solid", borderwidth=1, width=8).grid(
                    row=i+1, column=0, padx=1, pady=1)
            fila = []
            for j in range(4):
                e = ttk.Entry(frame, width=10, font=("Arial", 9, "bold"), justify="center")
                e.insert(0, str(DEFAULT_COSTS[i][j]))
                e.grid(row=i+1, column=j+1, padx=1, pady=1)
                fila.append(e)
            self.entradas_costos.append(fila)

    def _build_botones(self):
        
        frame = tk.Frame(self, bg="#34495e", height=50)
        frame.pack(fill="x", padx=0, pady=0)
        frame.pack_propagate(False)

        btn_frame = tk.Frame(frame, bg="#34495e")
        btn_frame.pack(pady=8)

        ttk.Button(btn_frame, text="Ejecutar Simulación", style='Action.TButton',
                  command=self.ejecutar_simulacion).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="Generar PDF", style='Action.TButton',
                  command=self.generar_pdf).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="Exportar CSV", style='Action.TButton',
                  command=self.exportar_csv).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="Ver Historial", style='Action.TButton',
                  command=self.ver_historial).pack(side="left", padx=5)

    def _build_resultados(self):
        """Construye la sección de resultados"""
        frame_principal = tk.Frame(self, bg="#f0f0f0")
        frame_principal.pack(fill="both", expand=True, padx=10, pady=5)

        # Resumen estadístico - altura fija menor
        frame_resumen = ttk.LabelFrame(frame_principal, text="Resumen Estadístico",
                                      style='Header.TLabelframe')
        frame_resumen.pack(fill="x", pady=(0, 5))

        self.texto_resumen = tk.Text(frame_resumen, height=5, font=("Courier New", 9),
                                     bg="#f8f9fa", relief="solid", borderwidth=1, wrap="none")
        self.texto_resumen.pack(fill="x", padx=5, pady=5)

        # Plan óptimo - expandible
        frame_plan = ttk.LabelFrame(frame_principal, text="Plan de Distribución Óptimo",
                                   style='Header.TLabelframe')
        frame_plan.pack(fill="both", expand=True)

        # Frame contenedor para tree y scrollbar
        tree_container = tk.Frame(frame_plan)
        tree_container.pack(fill="both", expand=True, padx=5, pady=5)

        # Configurar Treeview con columnas específicas
        columnas = ["Origen", "Ciudad A", "Ciudad B", "Ciudad C", "Ciudad D"]
        self.tree = ttk.Treeview(tree_container, columns=columnas, show="headings", height=10)
        
        # Configurar cada columna
        for i, col in enumerate(columnas):
            self.tree.heading(col, text=col)
            if i == 0:
                self.tree.column(col, anchor="w", width=150, stretch=True)
            else:
                self.tree.column(col, anchor="center", width=120, stretch=True)
        
        # Scrollbars
        scrollbar_y = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        scrollbar_x = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        # Posicionar elementos con grid para mejor control
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")
        
        tree_container.grid_rowconfigure(0, weight=1)
        tree_container.grid_columnconfigure(0, weight=1)

    def _parsear_entradas(self):
        supply_mu = [float(e.get()) for e in self.entradas_supply_mu]
        supply_sig = [float(e.get()) for e in self.entradas_supply_sig]
        demand_mu = [float(e.get()) for e in self.entradas_demand_mu]
        demand_sig = [float(e.get()) for e in self.entradas_demand_sig]
        costos = [[float(self.entradas_costos[i][j].get())
                   for j in range(4)] for i in range(4)]
        return ScenarioParams(
            supply_mu=supply_mu,
            supply_sigma=supply_sig,
            demand_mu=demand_mu,
            demand_sigma=demand_sig,
            costs=costos,
            trunc_k=3.0,
            balance_mode=self.modo_balanceo.get()
        )

    def ejecutar_simulacion(self):
        try:
            params = self._parsear_entradas()
            n = self.n_corridas_var.get()
            semilla = self.semilla_var.get()
            df = run_monte_carlo(n_runs=n, seed=semilla, params=params)
            self.df_ultima = df
            self.params_ultima = params
            resumen = summarize_results(df)
            self._mostrar_resumen(resumen)
            self._mostrar_mejor_plan(df)
            self._guardar_historial(df, params)
            messagebox.showinfo("Éxito", "Simulación completada exitosamente.")
        except Exception as ex:
            messagebox.showerror("Error", str(ex))

    def _mostrar_resumen(self, resumen):
        self.texto_resumen.delete("1.0", tk.END)
        lineas = [
            "═" * 65,
            f"  SIMULACIÓN MONTECARLO - {int(resumen['count'])} corridas",
            "═" * 65,
            f"  Costo Promedio:  ${resumen['mean']:>11,.2f}  |  Desv. Std: ${resumen['std']:>11,.2f}",
            f"  P05: ${resumen['p05']:>11,.2f}  |  P50: ${resumen['p50']:>11,.2f}  |  P95: ${resumen['p95']:>11,.2f}",
            f"  Mínimo: ${resumen['min']:>11,.2f}  |  Máximo: ${resumen['max']:>11,.2f}",
            "═" * 65
        ]
        self.texto_resumen.insert(tk.END, "\n".join(lineas))

    def _mostrar_mejor_plan(self, df):
        mejor = df.loc[df["total_cost"].idxmin()].to_dict()
        X = np.zeros((4, 4))
        for i in range(4):
            for j in range(4):
                key = f"x_{i}{j}"
                X[i, j] = mejor.get(key, 0.0)

        # Limpiar tabla
        for row in self.tree.get_children():
            self.tree.delete(row)

        # Insertar datos de cada central
        for i in range(4):
            valores = [f"Central {i+1}"]
            for j in range(4):
                valores.append(f"{X[i, j]:.2f}")
            self.tree.insert("", "end", values=valores, tags=('data',))
        
        self.tree.tag_configure('data', background='#e8f5e9')
        
        # Línea separadora vacía
        self.tree.insert("", "end", values=["─"*15, "─"*15, "─"*15, "─"*15, "─"*15], tags=('separator',))
        self.tree.tag_configure('separator', background='#f0f0f0')
        
        # Totales por columna (demanda satisfecha)
        totales = ["TOTAL ENTREGADO"]
        for j in range(4):
            total_col = sum(X[i, j] for i in range(4))
            totales.append(f"{total_col:.2f}")
        self.tree.insert("", "end", values=totales, tags=('totales',))
        self.tree.tag_configure('totales', background='#d1ecf1', font=('Arial', 9, 'bold'))
        
        # Línea separadora
        self.tree.insert("", "end", values=["═"*15, "═"*15, "═"*15, "═"*15, "═"*15], tags=('separator',))
        
        # Costo total
        self.tree.insert("", "end", values=[
            "COSTO TOTAL ÓPTIMO", f"${mejor['total_cost']:,.2f}", "", "", ""
        ], tags=('total',))
        
        self.tree.tag_configure('total', background='#fff3cd', font=('Arial', 10, 'bold'))

    def _guardar_historial(self, df, params):
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        resumen = summarize_results(df)
        fila = {
            "fecha_hora": ahora,
            "corridas": self.n_corridas_var.get(),
            "semilla": self.semilla_var.get(),
            "modo_balance": self.modo_balanceo.get(),
            "costo_medio": resumen["mean"],
            "costo_min": resumen["min"],
            "costo_max": resumen["max"]
        }
        for i, val in enumerate(params.supply_mu):
            fila[f"supply_mu_{i}"] = val
        for i, val in enumerate(params.demand_mu):
            fila[f"demand_mu_{i}"] = val
        for i in range(4):
            for j in range(4):
                fila[f"costo_{i}_{j}"] = params.costs[i][j]

        existe = os.path.exists(ARCHIVO_HISTORIAL)
        df_hist = pd.DataFrame([fila])
        df_hist.to_csv(ARCHIVO_HISTORIAL, mode="a",
                       header=not existe, index=False)

    def generar_pdf(self):
        """Genera un reporte PDF de la última simulación"""
        if self.df_ultima is None or self.params_ultima is None:
            messagebox.showwarning("Aviso", "Primero realiza una simulación.")
            return
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"Reporte_Simulacion_{timestamp}.pdf"
            
            doc = SimpleDocTemplate(filename, pagesize=letter,
                                   rightMargin=50, leftMargin=50,
                                   topMargin=50, bottomMargin=50)
            
            elementos = []
            styles = getSampleStyleSheet()
            
            # Estilo personalizado para título
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=16,
                textColor=colors.HexColor('#2c3e50'),
                spaceAfter=30,
                alignment=TA_CENTER,
                fontName='Helvetica-Bold'
            )
            
            # Título
            elementos.append(Paragraph("Reporte de simulación Metodo de Vogel - Montecarlo", title_style))
            elementos.append(Paragraph("Monohackers", title_style))
            elementos.append(Paragraph("Sistema de Distribución de Energía Eléctrica - ENEE", styles['Heading2']))
            elementos.append(Paragraph(f"Método de Vogel (Penalizaciones)", styles['Normal']))
            elementos.append(Paragraph(f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", 
                                      styles['Normal']))
            elementos.append(Spacer(1, 20))
            
            # Parámetros de simulación
            elementos.append(Paragraph("1. Parametros de simulación", styles['Heading2']))
            params_data = [
                ['Parámetro', 'Valor'],
                ['Número de corridas', str(self.n_corridas_var.get())],
                ['Semilla aleatoria', str(self.semilla_var.get())],
                ['Modo de balance', self.modo_balanceo.get().upper()],
            ]
            
            t = Table(params_data, colWidths=[3*inch, 2*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 50))
            
            # Capacidad de centrales
            elementos.append(Paragraph("2. Capacidad de centrales (Millones Kw)", styles['Heading2']))
            supply_data = [['Central', 'Capacidad μ (Mill. Kw)', 'Desviación σ']]
            for i in range(4):
                supply_data.append([
                    f'Central {i+1}',
                    f"{self.params_ultima.supply_mu[i]:.2f}",
                    f"{self.params_ultima.supply_sigma[i]:.2f}"
                ])
            
            t = Table(supply_data, colWidths=[2*inch, 2*inch, 2*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue)
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 30))
            
            # Demanda de ciudades
            elementos.append(Paragraph("3. Demanda de ciudades (Millones Kw)", styles['Heading2']))
            ciudades = ['A', 'B', 'C', 'D']
            demand_data = [['Ciudad', 'Demanda μ (Mill. Kw)', 'Desviación σ']]
            for j in range(4):
                demand_data.append([
                    f'Ciudad {ciudades[j]}',
                    f"{self.params_ultima.demand_mu[j]:.2f}",
                    f"{self.params_ultima.demand_sigma[j]:.2f}"
                ])
            
            t = Table(demand_data, colWidths=[2*inch, 2*inch, 2*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightcoral)
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 50))
            
            # Matriz de costos
            elementos.append(Paragraph("4. Matriz de costos ($/Millón Kw)", styles['Heading2']))
            cost_data = [[''] + [f'Ciudad {c}' for c in ciudades]]
            for i in range(4):
                fila = [f'Central {i+1}']
                for j in range(4):
                    fila.append(f"${self.params_ultima.costs[i][j]:.2f}")
                cost_data.append(fila)
            
            t = Table(cost_data, colWidths=[1.5*inch] + [1.3*inch]*4)
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('BACKGROUND', (0, 1), (0, -1), colors.grey),
                ('TEXTCOLOR', (0, 1), (0, -1), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (1, 1), (-1, -1), colors.lightyellow)
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 50))
            
            
            # Resultados estadísticos
            elementos.append(Paragraph("5. Resultados estadísticos", styles['Heading2']))
            resumen = summarize_results(self.df_ultima)
            stats_data = [
                ['Métrica', 'Valor'],
                ['Número de corridas', f"{int(resumen['count']):,}"],
                ['Costo promedio', f"${resumen['mean']:,.2f}"],
                ['Desviación estándar', f"${resumen['std']:,.2f}"],
                ['Percentil 5%', f"${resumen['p05']:,.2f}"],
                ['Mediana (P50)', f"${resumen['p50']:,.2f}"],
                ['Percentil 95%', f"${resumen['p95']:,.2f}"],
                ['Costo mínimo', f"${resumen['min']:,.2f}"],
                ['Costo máximo', f"${resumen['max']:,.2f}"],
            ]
            
            t = Table(stats_data, colWidths=[3*inch, 2.5*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2ecc71')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
                ('FONTNAME', (1, 1), (1, -1), 'Helvetica-Bold'),
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 50))
            
            # Plan óptimo
            elementos.append(Paragraph("6. Plan de distribución óptimo", styles['Heading2']))
            mejor = self.df_ultima.loc[self.df_ultima["total_cost"].idxmin()].to_dict()
            X = np.zeros((4, 4))
            for i in range(4):
                for j in range(4):
                    X[i, j] = mejor.get(f"x_{i}{j}", 0.0)
            
            ciudades_plan = ['A', 'B', 'C', 'D']
            plan_data = [['Origen'] + [f'Ciudad {c}' for c in ciudades_plan]]
            for i in range(4):
                fila = [f'Central {i+1}']
                for j in range(4):
                    fila.append(f"{X[i, j]:.2f}")
                plan_data.append(fila)
            
            # Agregar totales por columna (demanda satisfecha)
            totales_fila = ['TOTAL']
            for j in range(4):
                total_col = sum(X[i, j] for i in range(4))
                totales_fila.append(f"{total_col:.2f}")
            plan_data.append(totales_fila)
            
            t = Table(plan_data, colWidths=[1.5*inch] + [1.3*inch]*4)
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('BACKGROUND', (0, 1), (0, -2), colors.grey),
                ('TEXTCOLOR', (0, 1), (0, -2), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('BACKGROUND', (1, 1), (-1, -2), colors.lightgreen),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#95a5a6')),
                ('TEXTCOLOR', (0, -1), (-1, -1), colors.whitesmoke),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ]))
            elementos.append(t)
            elementos.append(Spacer(1, 12))
            
            # Agregar el costo total como párrafo destacado
            costo_style = ParagraphStyle(
                'CostoTotal',
                parent=styles['Normal'],
                fontSize=14,
                textColor=colors.HexColor('#2c3e50'),
                fontName='Helvetica-Bold',
                alignment=TA_CENTER,
                borderWidth=2,
                borderColor=colors.HexColor('#f39c12'),
                borderPadding=10,
                backColor=colors.HexColor('#fff3cd')
            )
            elementos.append(Paragraph(
                f"Costo total de la distribución óptima: ${mejor['total_cost']:,.2f}",
                costo_style
            ))
            elementos.append(Spacer(1, 10))
           
            
            # Notas finales
            elementos.append(Paragraph("7. Notas", styles['Heading2']))
            notas = f"""
            El plan óptimo mostrado corresponde a la configuración que produjo el menor 
            costo total entre todas las corridas de la simulación de Montecarlo.
            """
            elementos.append(Paragraph(notas, styles['Normal']))
            
            # Generar PDF
            doc.build(elementos)
            
            # Obtener ruta absoluta
            ruta_completa = os.path.abspath(filename)
            
            messagebox.showinfo("PDF Generado", 
                              f"Reporte guardado exitosamente:\n\n"
                              f"Archivo: {filename}\n\n"
                              f"Ruta completa:\n{ruta_completa}")
            
        except Exception as ex:
            messagebox.showerror("Error al generar PDF", str(ex))

    def exportar_csv(self):
        if self.df_ultima is None:
            messagebox.showwarning("Aviso", "Primero realiza una simulación.")
            return
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = f"resultados_simulacion_{timestamp}.csv"
            self.df_ultima.to_csv(path, index=False)
            messagebox.showinfo("Exportado", f"Resultados guardados en:\n{path}")
        except Exception as ex:
            messagebox.showerror("Error", str(ex))

    def ver_historial(self):
        if not os.path.exists(ARCHIVO_HISTORIAL):
            messagebox.showinfo("Historial vacío",
                                "Aún no se han guardado simulaciones.")
            return
        try:
            df = pd.read_csv(ARCHIVO_HISTORIAL)
            ventana = Toplevel(self)
            ventana.title("Historial de Simulaciones")
            ventana.geometry("1000x500")
            
            # Frame con scrollbar
            frame = tk.Frame(ventana)
            frame.pack(fill="both", expand=True, padx=10, pady=10)
            
            tree = ttk.Treeview(frame, columns=list(df.columns), show="headings")
            
            # Scrollbars
            vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            
            vsb.pack(side="right", fill="y")
            hsb.pack(side="bottom", fill="x")
            tree.pack(fill="both", expand=True)
            
            for col in df.columns:
                tree.heading(col, text=col)
                tree.column(col, width=120, anchor="center")
            
            for _, row in df.iterrows():
                tree.insert("", "end", values=list(row))
                
        except Exception as ex:
            messagebox.showerror("Error al cargar historial", str(ex))


if __name__ == "__main__":
    app = App()
    app.mainloop()