import streamlit as st
import pandas as pd
import re
import random
from collections import Counter
from datetime import datetime, timedelta

st.set_page_config(page_title="Mega Polla Fríos V4 - Definitivo", page_icon="🎰", layout="centered")

GRANJITA_ID = "1JpJgdyqu3HP4TlNyDocQ7WQjnsDfkUMP4Aj3q97TmHY"
LOTTO_ID = "1Wm31ULE_YckLHEaek8Kre42UMdglkli-QeLpHxzFf-I"
RULETA_ID = "1MG9Ycjikd2LunDtjFy7LHjM7arC5_P0Xymn8H7ABhVo"

ANIMALITOS_DICT = {
    0: "Delfín", 1: "Carnero", 2: "Toro", 3: "Ciempiés", 4: "Alacrán",
    5: "León", 6: "Rana", 7: "Perico", 8: "Ratón", 9: "Águila",
    10: "Tigre", 11: "Gato", 12: "Caballo", 13: "Mono", 14: "Paloma",
    15: "Zorro", 16: "Oso", 17: "Pavo", 18: "Burro", 19: "Chivo",
    20: "Cochino", 21: "Gallo", 22: "Camello", 23: "Cebra", 24: "Iguana",
    25: "Gallina", 26: "Vaca", 27: "Perro", 28: "Zamuro", 29: "Elefante",
    30: "Caimán", 31: "Lapa", 32: "Ardilla", 33: "Pescado", 34: "Venado",
    35: "Jirafa", 36: "Culebra", 100: "Ballena"
}

DIAS = {0: "LUNES", 1: "MARTES", 2: "MIÉRCOLES", 3: "JUEVES", 4: "VIERNES", 5: "SÁBADO", 6: "DOMINGO"}


def fmt_num(n):
    if n == 100: return "00"
    if n == 0: return "0"
    return f"{n:02d}"


def extraer_hora(hora_str):
    m = re.match(r'^(\d+):(\d+)\s*(AM|PM)$', str(hora_str).strip().upper())
    if not m: return 99
    h = int(m.group(1))
    suf = m.group(3)
    if suf == "AM":
        if h == 12: h = 0
    else:
        if h != 12: h += 12
    return h


@st.cache_data(ttl=120)
def cargar_hoja(sheet_id, nombre_loteria):
    try:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
        df_raw = pd.read_csv(url, header=None)
        filas_enc = []
        for f in range(len(df_raw)):
            v = str(df_raw.iloc[f, 0]).strip().lower()
            if v == "hora":
                filas_enc.append(f)
        registros = []
        for idx, fe in enumerate(filas_enc):
            ff = filas_enc[idx + 1] if idx + 1 < len(filas_enc) else len(df_raw)
            fechas_col = {}
            for col in range(1, len(df_raw.columns)):
                v = str(df_raw.iloc[fe, col]).strip()
                if re.match(r'^\d{1,2}/\d{1,2}/\d{4}$', v):
                    try:
                        fd = pd.to_datetime(v, format="%d/%m/%Y", errors="coerce")
                        if pd.notna(fd): fechas_col[col] = fd
                    except: pass
            ffd = min(ff, fe + 13)
            for col, fd in fechas_col.items():
                for fila in range(fe + 1, ffd):
                    hv = str(df_raw.iloc[fila, 0]).strip()
                    v = str(df_raw.iloc[fila, col]).strip()
                    if not v or v.lower() == "nan" or v.lower() == "hora":
                        continue
                    m = re.search(r'\((\d+)\)', v)
                    if m:
                        ns = m.group(1)
                        n = 100 if ns == "00" else int(ns)
                        hora_n = extraer_hora(hv)
                        if hora_n == 99:
                            continue
                        registros.append({
                            "fecha_dt": fd,
                            "fecha": fd.strftime("%d/%m/%Y"),
                            "hora_num": hora_n,
                            "numero": n,
                            "loteria": nombre_loteria
                        })
        df = pd.DataFrame(registros)
        if not df.empty:
            df = df.sort_values(["fecha_dt", "hora_num"], kind="stable").reset_index(drop=True)
        return df
    except Exception as e:
        st.error(f"Error {nombre_loteria}: {e}")
        return pd.DataFrame()


def calcular_dias_por_loteria(df, fecha_hoy):
    if df.empty: return {}
    df['fecha_dt'] = pd.to_datetime(df['fecha_dt'], errors='coerce')
    df = df.dropna(subset=['fecha_dt'])
    fecha_hoy_dt = pd.to_datetime(fecha_hoy)
    ultimos_dias = {}
    for animal in ANIMALITOS_DICT.keys():
        df_animal = df[df["numero"] == animal]
        if df_animal.empty:
            ultimos_dias[animal] = 99 
        else:
            ultima_fecha = df_animal['fecha_dt'].max()
            diferencia = (fecha_hoy_dt - pd.to_datetime(ultima_fecha)).days
            ultimos_dias[animal] = max(0, diferencia)
    return ultimos_dias


def calcular_fuerza_horaria(df_historico, hora_actual, turno_actual):
    if turno_actual == "mañana":
        horas_bloque = [9, 10, 11, 12, 13]
    else:
        horas_bloque = [15, 16, 17, 18, 19]
        
    horas_restantes = [h for h in horas_bloque if h >= hora_actual]
    
    if not horas_restantes:
        return {n: 1.0 for n in ANIMALITOS_DICT.keys()}

    df_turno = df_historico[df_historico["hora_num"].isin(horas_bloque)]
    if df_turno.empty:
        return {n: 1.0 for n in ANIMALITOS_DICT.keys()}

    p_W = len(horas_restantes) / len(horas_bloque)
    alpha = 2.0 
    fuerza_horaria = {}
    
    for animal in ANIMALITOS_DICT.keys():
        n_turno = len(df_turno[df_turno["numero"] == animal])
        df_restante = df_turno[df_turno["hora_num"].isin(horas_restantes)]
        c_W = len(df_restante[df_restante["numero"] == animal])
        fuerza = (c_W + alpha * p_W) / (n_turno + alpha) if (n_turno + alpha) > 0 else p_W
        multiplicador = 1.0 + (fuerza - p_W) 
        fuerza_horaria[animal] = max(0.5, min(2.0, multiplicador))
    return fuerza_horaria


def armar_pollas_definitivo(df_combinado, dias_ventana, hora_evaluacion, turno, dict_enjaulados_g, dict_enjaulados_l, dict_enjaulados_r):
    if df_combinado.empty: return [], []

    fechas_str = [d.strftime("%d/%m/%Y") for d in dias_ventana]
    df_vent = df_combinado[df_combinado["fecha"].isin(fechas_str)]
    if df_vent.empty: return [], []

    conteo = Counter(df_vent["numero"].tolist())
    fuerza_horaria = calcular_fuerza_horaria(df_combinado, hora_evaluacion, turno)

    pesos = {}
    for animal in ANIMALITOS_DICT.keys():
        peso_base = conteo.get(animal, 0) + 1
        if (dict_enjaulados_g.get(animal, 0) >= 10 or 
            dict_enjaulados_l.get(animal, 0) >= 10 or 
            dict_enjaulados_r.get(animal, 0) >= 10):
            peso_base = max(1, peso_base - 3) 
        pesos[animal] = peso_base * fuerza_horaria.get(animal, 1.0)

    lista_animales = list(pesos.keys())
    lista_pesos = list(pesos.values())
    seleccionados = []
    
    while len(seleccionados) < 12 and len(lista_animales) > 0:
        elegido = random.choices(lista_animales, weights=lista_pesos, k=1)[0]
        if elegido not in seleccionados:
            seleccionados.append(elegido)
            idx = lista_animales.index(elegido)
            lista_animales.pop(idx)
            lista_pesos.pop(idx)

    if len(seleccionados) < 12:
        for n in ANIMALITOS_DICT.keys():
            if n not in seleccionados:
                seleccionados.append(n)
            if len(seleccionados) >= 12: break

    return seleccionados[:6], seleccionados[6:12]


def mostrar_pollas(p1, p2):
    if p1 and p2:
        st.markdown("**🎯 POLLA 1:**")
        st.success(" - ".join([f"{fmt_num(n)} {ANIMALITOS_DICT[n]}" for n in p1]))
        st.markdown("**⚡ POLLA 2:**")
        st.info(" - ".join([f"{fmt_num(n)} {ANIMALITOS_DICT[n]}" for n in p2]))
    else:
        st.warning("Sin suficientes datos.")


def mostrar_panel_enjaulados(titulo, dias_dict):
    st.markdown(f"#### {titulo}")
    ordenados = sorted(dias_dict.items(), key=lambda x: x[1], reverse=True)
    
    st.markdown("*Top 5 Enjaulados:*")
    for num, dias in ordenados[:5]:
        if dias >= 10:
            st.error(f"🔴 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")
        elif dias >= 5:
            st.warning(f"🟡 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")
        else:
            st.success(f"🟢 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")
            
    st.markdown("*Top 5 Calientes:*")
    for num, dias in ordenados[-5:]:
        if dias >= 10:
            st.error(f"🔴 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")
        elif dias >= 5:
            st.warning(f"🟡 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")
        else:
            st.success(f"🟢 {fmt_num(num)} {ANIMALITOS_DICT[num]}: {dias} días")


def main():
    st.title("🎰 Mega Polla Fríos V4 - Definitivo")
    st.caption("Inteligencia Artificial · Probabilidad + Ventana Horaria")

    if 'turno_manual' not in st.session_state:
        st.session_state.turno_manual = None

    with st.spinner("Cargando las 3 loterías..."):
        df_g = cargar_hoja(GRANJITA_ID, "G")
        df_l = cargar_hoja(LOTTO_ID, "L")
        df_r = cargar_hoja(RULETA_ID, "R")

    if df_g.empty or df_l.empty or df_r.empty:
        st.error("No se pudieron cargar las loterías.")
        return

    ahora = datetime.now()
    hoy = ahora.date()
    hora_actual = ahora.hour
    hoy_str = hoy.strftime("%d/%m/%Y")
    nombre_dia = DIAS[hoy.weekday()]

    st.markdown(f"## 📅 Hoy es **{nombre_dia}**")
    st.caption(f"Fecha: {hoy_str} | Hora del dispositivo: {ahora.strftime('%I:%M %p')}")

    turno_por_reloj = "mañana" if (hora_actual < 13 or (hora_actual == 13 and ahora.minute <= 30)) else "tarde"
    turno_mostrar = st.session_state.turno_manual if st.session_state.turno_manual else turno_por_reloj

    st.markdown("### ⚙️ Control de Turno")
    col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 1])
    with col_btn1:
        if st.button("☀️ Ver Mañana"):
            st.session_state.turno_manual = "mañana"
            st.rerun()
    with col_btn2:
        if st.button("🌇 Ver Tarde"):
            st.session_state.turno_manual = "tarde"
            st.rerun()
    with col_btn3:
        if st.button("🔄 Automático (Reloj)"):
            st.session_state.turno_manual = None
            st.rerun()

    if turno_mostrar == "mañana":
        st.success("☀️ **TURNO SELECCIONADO: MAÑANA** (Recuerda jugar antes de las 9:00 AM)")
    else:
        st.warning("🌇 **TURNO SELECCIONADO: TARDE** (Recuerda jugar antes de las 3:00 PM)")

    if st.button("🔄 Recargar / Tirar Dados de Nuevo"):
        st.cache_data.clear()
        st.rerun()

    dias_g = calcular_dias_por_loteria(df_g, hoy)
    dias_l = calcular_dias_por_loteria(df_l, hoy)
    dias_r = calcular_dias_por_loteria(df_r, hoy)

    st.markdown("### 🧠 Panel de Control: Enjaulados y Calientes por Lotería")
    col1, col2, col3 = st.columns(3)
    with col1: mostrar_panel_enjaulados("🐴 Granjita", dias_g)
    with col2: mostrar_panel_enjaulados("🎫 Lotto", dias_l)
    with col3: mostrar_panel_enjaulados("🎡 Ruleta", dias_r)
            
    st.markdown("---")

    dia_semana = hoy.weekday()
    if dia_semana == 0:
        dias_ventana = [hoy - timedelta(days=2), hoy - timedelta(days=1)]
    elif dia_semana == 1:
        dias_ventana = [hoy - timedelta(days=2), hoy - timedelta(days=1)]
    else:
        inicio = hoy - timedelta(days=dia_semana)
        dias_ventana = []
        d = inicio
        while d < hoy:
            dias_ventana.append(d)
            d += timedelta(days=1)

    dias_analisis = dias_ventana + [hoy]

    st.markdown("## 🎯 POLLAS DE JUGADA")
    
    if turno_mostrar == "mañana":
        st.markdown("### 🌅 SUPER POLLA MAÑANA (9AM-1PM)")
        g_m = df_g[(df_g["hora_num"] >= 9) & (df_g["hora_num"] <= 13)]
        l_m = df_l[(df_l["hora_num"] >= 9) & (df_l["hora_num"] <= 13)]
        r_m = df_r[(df_r["hora_num"] >= 9) & (df_r["hora_num"] <= 13)]
        df_m = pd.concat([g_m, l_m, r_m], ignore_index=True)
        
        p1_m, p2_m = armar_pollas_definitivo(df_m, dias_analisis, 9, "mañana", dias_g, dias_l, dias_r)
        mostrar_pollas(p1_m, p2_m)
    else:
        st.markdown("### 🌇 SUPER POLLA TARDE (3PM-7PM)")
        g_t = df_g[(df_g["hora_num"] >= 15) & (df_g["hora_num"] <= 19)]
        l_t = df_l[(df_l["hora_num"] >= 15) & (df_l["hora_num"] <= 19)]
        r_t = df_r[(df_r["hora_num"] >= 15) & (df_r["hora_num"] <= 19)]
        df_t = pd.concat([g_t, l_t, r_t], ignore_index=True)
        
        p1_t, p2_t = armar_pollas_definitivo(df_t, dias_analisis, 15, "tarde", dias_g, dias_l, dias_r)
        mostrar_pollas(p1_t, p2_t)

    st.markdown("---")
    st.caption("Módulo de Inteligencia - Fase 4.4: Panel Visual Ampliado (Top 5)")


if __name__ == "__main__":
    main()
