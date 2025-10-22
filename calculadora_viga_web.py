"""
CALCULADORA DE VIGAS NSR-10 - APLICACIÓN WEB
Streamlit App - Responsive para PC y móvil
INVERSIONES Y CONSTRUCCIONES JEANCA
"""

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from datetime import datetime
import math
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
import os
import io
from PIL import Image as PILImage

# Configuración de la página
st.set_page_config(
    page_title="JEANCA - Calculadora de Vigas",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado para mejorar la apariencia
st.markdown("""
    <style>
    .main {
        padding: 0rem 1rem;
    }
    .stButton>button {
        width: 100%;
        background-color: #1a5490;
        color: white;
        font-weight: bold;
        border-radius: 5px;
        padding: 0.5rem 1rem;
        border: none;
    }
    .stButton>button:hover {
        background-color: #2c3e50;
        border: none;
    }
    .titulo-principal {
        text-align: center;
        color: #1a5490;
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    .subtitulo {
        text-align: center;
        color: #5a6c7d;
        font-size: 1.2rem;
        margin-bottom: 2rem;
    }
    .resultado-box {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 5px;
        border-left: 4px solid #1a5490;
        margin: 1rem 0;
    }
    .metric-card {
        background-color: white;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        text-align: center;
    }
    </style>
""", unsafe_allow_html=True)

class CalculadoraVigas:
    def __init__(self):
        self.areas_varillas = {3: 0.71, 4: 1.27, 5: 1.98, 6: 2.84, 7: 3.87, 8: 5.07}
        
    def calcular_momentos_cortantes(self, tipo_viga, L, L1, L2, Wu):
        """Calcula momentos y cortantes según tipo de viga"""
        if tipo_viga == "Simplemente apoyada":
            M_max_pos = (Wu * L**2) / 8
            M_max_neg = 0
            V_max = (Wu * L) / 2
            x_M_max = L / 2
            
        elif tipo_viga == "Continua (2 luces)":
            L_prom = (L1 + L2) / 2
            M_max_neg = -(Wu * L_prom**2) / 8
            M_max_pos = (Wu * L_prom**2) / 16
            V_max = 0.625 * Wu * L_prom
            x_M_max = L_prom / 2
            
        elif tipo_viga == "Voladizo":
            M_max_neg = -(Wu * L**2) / 2
            M_max_pos = 0
            V_max = Wu * L
            x_M_max = L
            
        return M_max_pos, M_max_neg, V_max, x_M_max
    
    def disenar_flexion(self, M_max, b, h, fc, fy):
        """Diseña el acero de flexión"""
        if M_max == 0:
            return 0, 0, 0, 0
            
        recubrimiento = 4
        estribo = 1
        d = h - recubrimiento - estribo - 1.27
        
        phi = 0.9
        M_u = abs(M_max) * 100  # kg-cm
        
        As_req = M_u / (phi * fy * 0.9 * d)
        
        # Acero mínimo
        As_min = max(
            (0.8 * math.sqrt(fc) / fy) * b * d,
            (14 / fy) * b * d
        )
        
        As_colocar = max(As_req, As_min)
        
        # Seleccionar varillas
        diam, num = self.seleccionar_varillas(As_colocar, b, recubrimiento)
        
        return As_req, As_min, diam, num
    
    def seleccionar_varillas(self, As_req, b, recubrimiento):
        """Selecciona cantidad y diámetro de varillas"""
        for diam in [5, 6, 7, 8, 4]:
            area_var = self.areas_varillas[diam]
            num = math.ceil(As_req / area_var)
            
            sep_min = 2.5
            ancho_necesario = num * diam/3.3 + (num-1) * sep_min + 2*recubrimiento
            
            if ancho_necesario <= b:
                return diam, num
        
        return 4, math.ceil(As_req / self.areas_varillas[4])
    
    def disenar_cortante(self, V_max, b, h, fc, fy):
        """Diseña los estribos"""
        d = h - 5.27
        phi_v = 0.75
        
        Vc = 0.53 * math.sqrt(fc) * b * d
        phi_Vc = phi_v * Vc
        
        if V_max <= phi_Vc / 2:
            estribo_diam = 3
            estribo_sep = 30
        else:
            Vs_req = (V_max / phi_v) - Vc
            estribo_diam = 3
            Av = 2 * 0.71
            
            s_req = (Av * fy * d) / Vs_req
            s_max = min(d/2, 30)
            
            estribo_sep = min(s_req, s_max)
        
        return estribo_diam, estribo_sep, phi_Vc
    
    def generar_diagramas(self, tipo_viga, L, L1, L2, Wu, M_max_neg):
        """Genera diagramas de momento y cortante"""
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6))
        
        if tipo_viga == "Simplemente apoyada":
            x = np.linspace(0, L, 100)
            M = (Wu * x * (L - x)) / 2
            V = Wu * (L/2 - x)
            
        elif tipo_viga == "Continua (2 luces)":
            x1 = np.linspace(0, L1, 50)
            x2 = np.linspace(L1, L1 + L2, 50)
            
            M1 = (Wu * x1 * (L1 - x1)) / 2 - abs(M_max_neg) * (x1 / L1)
            M2 = (Wu * (x2-L1) * (L2 - (x2-L1))) / 2 - abs(M_max_neg) * ((L1+L2-x2) / L2)
            
            x = np.concatenate([x1, x2])
            M = np.concatenate([M1, M2])
            
            V1 = Wu * (L1/2 - x1)
            V2 = Wu * (L2/2 - (x2-L1))
            V = np.concatenate([V1, V2])
            
        elif tipo_viga == "Voladizo":
            x = np.linspace(0, L, 100)
            M = -(Wu * x**2) / 2
            V = -Wu * x
        
        # Diagrama de momento
        ax1.plot(x, M, 'b-', linewidth=2.5)
        ax1.fill_between(x, M, alpha=0.3)
        ax1.grid(True, alpha=0.3, linestyle='--')
        ax1.set_xlabel('Distancia (m)', fontsize=10, fontweight='bold')
        ax1.set_ylabel('Momento (kg-m)', fontsize=10, fontweight='bold')
        ax1.set_title('DIAGRAMA DE MOMENTO FLECTOR', fontsize=12, fontweight='bold')
        ax1.axhline(y=0, color='k', linestyle='-', linewidth=1)
        
        # Diagrama de cortante
        ax2.plot(x, V, 'r-', linewidth=2.5)
        ax2.fill_between(x, V, alpha=0.3, color='red')
        ax2.grid(True, alpha=0.3, linestyle='--')
        ax2.set_xlabel('Distancia (m)', fontsize=10, fontweight='bold')
        ax2.set_ylabel('Cortante (kg)', fontsize=10, fontweight='bold')
        ax2.set_title('DIAGRAMA DE CORTANTE', fontsize=12, fontweight='bold')
        ax2.axhline(y=0, color='k', linestyle='-', linewidth=1)
        
        plt.tight_layout()
        
        return fig
    
    def generar_esquema_armado(self, b, h, L, num_inf, diam_inf, num_sup, diam_sup, estribo_sep):
        """Genera esquema de armado"""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        
        # VISTA LONGITUDINAL
        ax1.set_xlim(-10, L * 100 + 50)
        ax1.set_ylim(-10, h + 20)
        ax1.set_aspect('equal')
        
        # Viga
        rect = plt.Rectangle((0, 0), L * 100, h, 
                            fill=False, edgecolor='black', linewidth=2)
        ax1.add_patch(rect)
        
        # Acero inferior
        if num_inf > 0:
            y_inf = 4
            ax1.plot([10, L * 100 - 10], [y_inf, y_inf], 
                    'b-', linewidth=3, label=f'Acero inferior {num_inf}Ø{diam_inf}/8"')
        
        # Acero superior
        if num_sup > 0:
            y_sup = h - 4
            ax1.plot([10, L * 100 - 10], [y_sup, y_sup], 
                    'r-', linewidth=3, label=f'Acero superior {num_sup}Ø{diam_sup}/8"')
        
        # Estribos
        num_estribos = int((L * 100) / estribo_sep) + 1
        for i in range(0, num_estribos, 3):  # Dibujar cada 3 para no saturar
            x_est = i * estribo_sep
            ax1.plot([x_est, x_est], [2, h-2], 'g-', linewidth=1.5)
        
        ax1.set_title('VISTA LONGITUDINAL', fontsize=11, fontweight='bold')
        ax1.set_xlabel('Longitud (cm)', fontsize=9)
        ax1.grid(True, alpha=0.2)
        ax1.legend(loc='upper right', fontsize=8)
        
        # SECCIÓN TRANSVERSAL
        ax2.set_xlim(-5, b + 5)
        ax2.set_ylim(-5, h + 5)
        ax2.set_aspect('equal')
        
        # Sección
        rect2 = plt.Rectangle((0, 0), b, h, 
                             fill=True, facecolor='lightgray', 
                             edgecolor='black', linewidth=2)
        ax2.add_patch(rect2)
        
        # Varillas inferiores
        if num_inf > 0:
            espaciamiento = (b - 8) / (num_inf - 1) if num_inf > 1 else 0
            for i in range(num_inf):
                x_var = 4 + i * espaciamiento if num_inf > 1 else b / 2
                circle = plt.Circle((x_var, 4), diam_inf/3.3/2, 
                                  color='blue', fill=True)
                ax2.add_patch(circle)
        
        # Varillas superiores
        if num_sup > 0:
            espaciamiento = (b - 8) / (num_sup - 1) if num_sup > 1 else 0
            for i in range(num_sup):
                x_var = 4 + i * espaciamiento if num_sup > 1 else b / 2
                circle = plt.Circle((x_var, h - 4), diam_sup/3.3/2, 
                                  color='red', fill=True)
                ax2.add_patch(circle)
        
        # Estribo
        estribo_x = [2, b-2, b-2, 2, 2]
        estribo_y = [2, 2, h-2, h-2, 2]
        ax2.plot(estribo_x, estribo_y, 'g-', linewidth=2)
        
        # Cotas
        ax2.text(b/2, -3, f'b = {b} cm', ha='center', fontsize=9, fontweight='bold')
        ax2.text(-3, h/2, f'h = {h} cm', ha='center', rotation=90, 
                fontsize=9, fontweight='bold')
        
        ax2.set_title('SECCIÓN TRANSVERSAL', fontsize=11, fontweight='bold')
        ax2.grid(True, alpha=0.2)
        
        plt.tight_layout()
        
        return fig
    
    def calcular_materiales(self, b, h, L, num_inf, diam_inf, num_sup, diam_sup, estribo_diam, estribo_sep):
        """Calcula materiales"""
        # Concreto
        volumen = (b * h * L * 100) / 1000000
        concreto = volumen * 1.05
        
        # Acero
        peso_acero = 7850
        peso_total = 0
        
        if num_inf > 0:
            area_var = self.areas_varillas[diam_inf]
            peso_unit = (area_var / 100) * peso_acero / 1000
            peso_total += num_inf * L * peso_unit * 1.10
        
        if num_sup > 0:
            area_var = self.areas_varillas[diam_sup]
            peso_unit = (area_var / 100) * peso_acero / 1000
            peso_total += num_sup * L * peso_unit * 1.10
        
        # Estribos
        perimetro = 2 * (b + h) + 20
        num_estribos = int((L * 100) / estribo_sep) + 1
        long_estribos = (perimetro * num_estribos) / 100
        area_est = self.areas_varillas[estribo_diam]
        peso_total += (area_est / 100) * peso_acero / 1000 * long_estribos * 1.10
        
        # Formaleta
        formaleta = (2 * h * L * 100 + b * L * 100) / 10000
        
        return concreto, peso_total, formaleta

# Inicializar calculadora
calc = CalculadoraVigas()

# HEADER
st.markdown('<p class="titulo-principal">🏗️ CALCULADORA DE VIGAS NSR-10</p>', unsafe_allow_html=True)
st.markdown('<p class="subtitulo">INVERSIONES Y CONSTRUCCIONES JEANCA<br>Invertir con visión, construir con pasión</p>', unsafe_allow_html=True)

# Logo (si existe)
if os.path.exists('logo_jeanca.png'):
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.image('logo_jeanca.png', width=300)

st.markdown("---")

# SIDEBAR - Datos de entrada
with st.sidebar:
    st.header("📝 DATOS DE ENTRADA")
    
    # Información del proyecto
    st.subheader("Información del Proyecto")
    proyecto = st.text_input("Nombre del proyecto", "Proyecto Ejemplo")
    ubicacion = st.text_input("Ubicación", "Cúcuta, Colombia")
    
    st.markdown("---")
    
    # Tipo de viga
    st.subheader("Tipo de Viga")
    tipo_viga = st.selectbox(
        "Seleccione el tipo",
        ["Simplemente apoyada", "Continua (2 luces)", "Voladizo"]
    )
    
    st.markdown("---")
    
    # Geometría
    st.subheader("📏 Geometría")
    
    if tipo_viga == "Continua (2 luces)":
        L1 = st.number_input("Luz 1 (m)", min_value=0.5, max_value=20.0, value=5.0, step=0.5)
        L2 = st.number_input("Luz 2 (m)", min_value=0.5, max_value=20.0, value=5.0, step=0.5)
        L = L1 + L2
        st.info(f"Luz total: {L:.2f} m")
    else:
        L = st.number_input("Luz libre (m)", min_value=0.5, max_value=20.0, value=5.0, step=0.5)
        L1 = L2 = 0
    
    col1, col2 = st.columns(2)
    with col1:
        b = st.number_input("Base (cm)", min_value=15, max_value=100, value=25, step=5)
    with col2:
        h = st.number_input("Altura (cm)", min_value=20, max_value=150, value=50, step=5)
    
    st.markdown("---")
    
    # Cargas
    st.subheader("⚖️ Cargas")
    CM = st.number_input("Carga muerta (kg/m)", min_value=0, max_value=10000, value=500, step=50)
    CV = st.number_input("Carga viva (kg/m)", min_value=0, max_value=10000, value=300, step=50)
    Wu = 1.2 * CM + 1.6 * CV
    st.success(f"**Wu = {Wu:.2f} kg/m**")
    
    st.markdown("---")
    
    # Materiales
    st.subheader("🏗️ Materiales")
    fc = st.number_input("f'c (kg/cm²)", min_value=140, max_value=420, value=210, step=35)
    fy = st.number_input("fy (kg/cm²)", min_value=2400, max_value=5000, value=4200, step=200)
    
    st.markdown("---")
    
    # Botón de cálculo
    calcular = st.button("🔍 CALCULAR DISEÑO", use_container_width=True)

# ÁREA PRINCIPAL - Resultados
if calcular:
    with st.spinner('Calculando diseño estructural...'):
        
        # Cálculos
        M_max_pos, M_max_neg, V_max, x_M_max = calc.calcular_momentos_cortantes(
            tipo_viga, L, L1, L2, Wu
        )
        
        # Diseño a flexión
        As_req_pos, As_min_pos, diam_inf, num_inf = calc.disenar_flexion(
            M_max_pos, b, h, fc, fy
        )
        
        As_req_neg, As_min_neg, diam_sup, num_sup = calc.disenar_flexion(
            M_max_neg, b, h, fc, fy
        )
        
        # Diseño a cortante
        estribo_diam, estribo_sep, phi_Vc = calc.disenar_cortante(
            V_max, b, h, fc, fy
        )
        
        # Materiales
        concreto, acero, formaleta = calc.calcular_materiales(
            b, h, L, num_inf, diam_inf, num_sup, diam_sup, estribo_diam, estribo_sep
        )
        
        # MOSTRAR RESULTADOS
        st.success("✅ Cálculo completado exitosamente!")
        
        # Tabs para organizar información
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Análisis", "🔧 Diseño", "📐 Esquemas", "📋 Materiales"])
        
        with tab1:
            st.header("📊 Análisis Estructural")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric(
                    label="Momento Positivo",
                    value=f"{M_max_pos:.2f} kg-m",
                    delta="Fibra inferior"
                )
            
            with col2:
                if M_max_neg < 0:
                    st.metric(
                        label="Momento Negativo",
                        value=f"{abs(M_max_neg):.2f} kg-m",
                        delta="Fibra superior"
                    )
                else:
                    st.metric(label="Momento Negativo", value="0 kg-m")
            
            with col3:
                st.metric(
                    label="Cortante Máximo",
                    value=f"{V_max:.2f} kg",
                    delta="En apoyos"
                )
            
            st.markdown("---")
            
            # Diagramas
            st.subheader("Diagramas de Momento y Cortante")
            fig_diagramas = calc.generar_diagramas(tipo_viga, L, L1, L2, Wu, M_max_neg)
            st.pyplot(fig_diagramas)
        
        with tab2:
            st.header("🔧 Diseño Estructural NSR-10")
            
            # Diseño a flexión
            st.subheader("Diseño a Flexión")
            
            d = h - 5.27
            st.info(f"Peralte efectivo: **d = {d:.2f} cm**")
            
            col1, col2 = st.columns(2)
            
            with col1:
                if num_inf > 0:
                    st.markdown("**Momento Positivo (+)**")
                    st.write(f"As requerida: {As_req_pos:.2f} cm²")
                    st.write(f"As mínima: {As_min_pos:.2f} cm²")
                    As_col_inf = num_inf * calc.areas_varillas[diam_inf]
                    st.success(f"**Refuerzo: {num_inf} Ø {diam_inf}/8\"**")
                    st.write(f"As colocada: {As_col_inf:.2f} cm²")
            
            with col2:
                if num_sup > 0:
                    st.markdown("**Momento Negativo (-)**")
                    st.write(f"As requerida: {As_req_neg:.2f} cm²")
                    st.write(f"As mínima: {As_min_neg:.2f} cm²")
                    As_col_sup = num_sup * calc.areas_varillas[diam_sup]
                    st.success(f"**Refuerzo: {num_sup} Ø {diam_sup}/8\"**")
                    st.write(f"As colocada: {As_col_sup:.2f} cm²")
            
            st.markdown("---")
            
            # Diseño a cortante
            st.subheader("Diseño a Cortante")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("φVc", f"{phi_Vc:.2f} kg")
            with col2:
                st.metric("Vu", f"{V_max:.2f} kg")
            with col3:
                st.success(f"**Estribos: Ø {estribo_diam}/8\" @ {estribo_sep:.0f} cm**")
        
        with tab3:
            st.header("📐 Esquemas de Armado")
            
            fig_esquema = calc.generar_esquema_armado(
                b, h, L, num_inf, diam_inf, num_sup, diam_sup, estribo_sep
            )
            st.pyplot(fig_esquema)
            
            st.info("💡 **Nota:** Los esquemas muestran la distribución del acero de refuerzo en vista longitudinal y sección transversal.")
        
        with tab4:
            st.header("📋 Listado de Materiales")
            
            # Crear dataframe
            materiales_data = {
                'Material': [
                    f"Concreto f'c = {fc} kg/cm²",
                    f"Acero fy = {fy} kg/cm²",
                    "Formaleta"
                ],
                'Cantidad': [
                    f"{concreto:.3f}",
                    f"{acero:.2f}",
                    f"{formaleta:.2f}"
                ],
                'Unidad': ['m³', 'kg', 'm²'],
                'Observaciones': [
                    'Incluye 5% desperdicio',
                    'Incluye 10% desperdicio',
                    'Área de contacto'
                ]
            }
            
            df_materiales = pd.DataFrame(materiales_data)
            
            st.dataframe(df_materiales, use_container_width=True, hide_index=True)
            
            # Resumen visual
            st.markdown("---")
            st.subheader("Resumen Visual")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.markdown("### 🏗️")
                st.markdown(f"**{concreto:.3f} m³**")
                st.markdown("Concreto")
                st.markdown('</div>', unsafe_allow_html=True)
            
            with col2:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.markdown("### ⚙️")
                st.markdown(f"**{acero:.2f} kg**")
                st.markdown("Acero")
                st.markdown('</div>', unsafe_allow_html=True)
            
            with col3:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.markdown("### 📦")
                st.markdown(f"**{formaleta:.2f} m²**")
                st.markdown("Formaleta")
                st.markdown('</div>', unsafe_allow_html=True)
        
        # Exportar resultados
        st.markdown("---")
        st.header("📥 Exportar Resultados")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Crear Excel
            buffer = io.BytesIO()
            
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                # Hoja 1: Datos de entrada
                datos_entrada = pd.DataFrame({
                    'Parámetro': ['Proyecto', 'Ubicación', 'Tipo de viga', 'Luz (m)', 
                                 'Base (cm)', 'Altura (cm)', 'CM (kg/m)', 'CV (kg/m)', 
                                 "f'c (kg/cm²)", 'fy (kg/cm²)'],
                    'Valor': [proyecto, ubicacion, tipo_viga, L, b, h, CM, CV, fc, fy]
                })
                datos_entrada.to_excel(writer, sheet_name='Datos de Entrada', index=False)
                
                # Hoja 2: Resultados
                resultados = pd.DataFrame({
                    'Concepto': ['M+ (kg-m)', 'M- (kg-m)', 'V (kg)', 
                                'Acero inferior', 'Acero superior', 'Estribos'],
                    'Valor': [f"{M_max_pos:.2f}", f"{abs(M_max_neg):.2f}", f"{V_max:.2f}",
                             f"{num_inf} Ø {diam_inf}/8\"" if num_inf > 0 else "N/A",
                             f"{num_sup} Ø {diam_sup}/8\"" if num_sup > 0 else "N/A",
                             f"Ø {estribo_diam}/8\" @ {estribo_sep:.0f} cm"]
                })
                resultados.to_excel(writer, sheet_name='Resultados', index=False)
                
                # Hoja 3: Materiales
                df_materiales.to_excel(writer, sheet_name='Materiales', index=False)
            
            buffer.seek(0)
            
            st.download_button(
                label="📊 Descargar Excel",
                data=buffer,
                file_name=f"Viga_{proyecto}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        
        with col2:
            st.info("📄 Generación de PDF: Próximamente disponible")
            # Aquí puedes agregar la funcionalidad de PDF si lo necesitas

# FOOTER
st.markdown("---")
st.markdown("""
    <div style='text-align: center; color: #5a6c7d;'>
        <p><strong>INVERSIONES Y CONSTRUCCIONES JEANCA</strong></p>
        <p style='font-size: 0.9rem;'>Invertir con visión, construir con pasión</p>
        <p style='font-size: 0.8rem;'>© 2025 - Todos los derechos reservados</p>
        <p style='font-size: 0.8rem;'>Diseño conforme a NSR-10</p>
    </div>
""", unsafe_allow_html=True)