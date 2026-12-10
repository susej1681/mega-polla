import streamlit as st
import pandas as pd
import numpy as np
import re
import random
from collections import Counter
from datetime import datetime, timedelta

st.set_page_config(page_title="Mega Polla V5.1 - Alineación y Variación", page_icon="🧠", layout="centered")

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

def obtener_terminal(n):
    return 0 if n == 100 else n % 10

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
        filas_enc = [f for f in range(len(df_raw)) if str(df_raw.iloc[f, 0]).strip().lower() == "hora"]

        registros = []
        for idx, fe in enumerate(filas_enc):
            ff = filas_enc[idx + 1] if idx + 1 < len(filas_enc) else len(df_raw)
            fechas_col = {}
            for col in range(1, len(df_raw.columns)):
                v = str(df_raw.iloc[fe, col]).strip()
                if re.match(r'^\d{1,2}/\d{1,2}/\d{4}$', v):
                    fd = pd.to_datetime(v, format="%d/%m/%Y", errors="coerce")
                    if pd.notna(fd):
                        fechas_col[col] = fd

            ffd = min(ff, fe + 13)
            for col, fd in fechas_col.items():
                for fila in range(fe + 1, ffd):
                    hv = str(df_raw.iloc[fila, 0]).strip()
                    v = str(df_raw.iloc[fila, col]).strip()
                    if not v or v.lower() in ("nan", "hora"):
                        continue
                    m = re.search(r'\((\d+)\)', v)
                    if m:
                        ns = m.group(1)
                        n = 100 if ns == "00" else int(ns)
                        hora_n = extraer_hora(hv)
                        if hora_n != 99:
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
        st.error(f"Error cargando {nombre_loteria}: {e}")
        return pd.DataFrame()

def ponderar_seleccion(candidatos, pesos_dict, k, rng, excluidos):
    disponibles = [n for n in candidatos if n not in excluidos]
    elegidos = []
    for _ in range(min(k, len(disponibles))):
        pesos = [max(0.1, pesos_dict.get(n, 1.0)) for n in disponibles]
        pick = rng.choices(disponibles, weights=pesos, k=1)[0]
        elegidos.append(pick)
        disponibles.remove(pick)
    return elegidos

def construir_alineacion(df_g, df_l, df_r, hoy, turno, var_idx, usados_en_sesion):
    df_comb = pd.concat([df_g, df_l, df_r], ignore_index=True)
    if df_comb.empty:
        return [], [], []

    # Ciclo semanal (lunes a hoy)
    dia_sem = hoy.weekday()
    inicio_semana = hoy - timedelta(days=dia_sem)
    df_sem = df_comb[(df_comb["fecha_dt"] >= pd.to_datetime(inicio_semana)) &
                     (df_comb["fecha_dt"] <= pd.to_datetime(hoy))]
    conteo_sem = Counter(df_sem["numero"])

    # Cruce entre loterías en los últimos 3 días
    limite_cruce = pd.to_datetime(hoy) - timedelta(days=3)
    df_cruce = df_comb[df_comb["fecha_dt"] >= limite_cruce]
    loterias_por_num = df_cruce.groupby("numero")["loteria"].nunique().to_dict()

    # Ventana de impacto: prioriza horas cercanas al golpe (11-12 AM / 5-6 PM)
    if turno == "mañana":
        horas_pulso = [9, 10, 11, 12, 13]
        horas_golpe = [11, 12]
    else:
        horas_pulso = [15, 16, 17, 18, 19]
        horas_golpe = [17, 18]

    df_pulso = df_comb[(df_comb["fecha_dt"] >= pd.to_datetime(hoy) - timedelta(days=14)) &
                       (df_comb["hora_num"].isin(horas_pulso))]
    conteo_pulso = Counter(df_pulso["numero"])

    df_golpe = df_comb[(df_comb["fecha_dt"] >= pd.to_datetime(hoy) - timedelta(days=21)) &
                       (df_comb["hora_num"].isin(horas_golpe))]
    conteo_golpe = Counter(df_golpe["numero"])

    # Semilla determinística por fecha + turno + var_idx para que NO cambie al recargar
    semilla_str = f"{hoy.strftime('%Y%m%d')}-{turno}-{var_idx}"
    rng = random.Random(semilla_str)

    pesos_ritmo = {}
    pesos_golpe = {}
    pesos_rotacion = {}

    for n in ANIMALITOS_DICT:
        c_sem = conteo_sem.get(n, 0)
        c_lot = loterias_por_num.get(n, 0)
        c_pul = conteo_pulso.get(n, 0)
        c_gol = conteo_golpe.get(n, 0)

        # Penaliza saturación extrema (>6 en semana) y castiga si ya salió en esta variación
        factor_saturacion = 0.45 if c_sem >= 6 else (1.35 if 1 <= c_sem <= 4 else 0.8)
        factor_cruce = 1.4 if c_lot >= 2 else 1.0
        factor_uso = 0.25 if n in usados_en_sesion else 1.0

        pesos_ritmo[n] = (1.0 + c_sem * 1.2 + c_pul * 0.6) * factor_saturacion * factor_cruce * factor_uso
        pesos_golpe[n] = (1.0 + c_gol * 1.8 + c_pul * 0.8) * factor_saturacion * factor_uso
        # Rotación: da aire a números con poco ruido o movimiento moderado
        pesos_rotacion[n] = (2.2 if c_sem in (0, 1, 2) else 0.9) * factor_cruce * factor_uso

    todos = list(ANIMALITOS_DICT.keys())
    elegidos = []

    # 2 de ritmo y cruce + 2 de ventana de golpe + 2 de rotación fresca = 6 animales alineados
    p_ritmo = ponderar_seleccion(todos, pesos_ritmo, 2, rng, elegidos)
    elegidos.extend(p_ritmo)

    p_golpe = ponderar_seleccion(todos, pesos_golpe, 2, rng, elegidos)
    elegidos.extend(p_golpe)

    p_rot = ponderar_seleccion(todos, pesos_rotacion, 2, rng, elegidos)
    elegidos.extend(p_rot)

    return elegidos, p_ritmo, p_golpe

def main():
    st.title("🧠 Mega Polla V5.1 · Alineación & Variación")
    st.caption("Persistencia al recargar + Rotación controlada por franja de impacto")

    if "turno_manual" not in st.session_state:
        st.session_state.turno_manual = None
    if "var_idx" not in st.session_state:
        st.session_state.var_idx = 0
    if "historial_sugeridos" not in st.session_state:
        st.session_state.historial_sugeridos = set()

    with st.spinner("Cargando datos de las 3 loterías..."):
        df_g = cargar_hoja(GRANJITA_ID, "Granjita")
        df_l = cargar_hoja(LOTTO_ID, "Lotto")
        df_r = cargar_hoja(RULETA_ID, "Ruleta")

    if df_g.empty or df_l.empty or df_r.empty:
        st.error("No se pudieron cargar las hojas. Revisa conexión o permisos.")
        return

    ahora = datetime.now()
    hoy = ahora.date()
    hora_actual = ahora.hour

    st.markdown(f"### 📅 {DIAS[hoy.weekday()]} {hoy.strftime('%d/%m/%Y')} · 🕒 {ahora.strftime('%I:%M %p')}")

    turno_reloj = "mañana" if (hora_actual < 13 or (hora_actual == 13 and ahora.minute <= 30)) else "tarde"
    turno_activo = st.session_state.turno_manual if st.session_state.turno_manual else turno_reloj

    c1, c2, c3 = st.columns(3)
    if c1.button("☀️ Turno Mañana"):
        st.session_state.turno_manual = "mañana"
        st.rerun()
    if c2.button("🌇 Turno Tarde"):
        st.session_state.turno_manual = "tarde"
        st.rerun()
    if c3.button("⏱️ Automático"):
        st.session_state.turno_manual = None
        st.rerun()

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔄 Recargar Datos (Mantiene Jugada)"):
            st.cache_data.clear()
            st.rerun()
    with col_b:
        if st.button("🎲 Variar Jugada (Nueva Alineación)"):
            st.session_state.var_idx += 1
            st.rerun()

    jugada_6, base_ritmo, base_golpe = construir_alineacion(
        df_g, df_l, df_r, hoy, turno_activo,
        st.session_state.var_idx, st.session_state.historial_sugeridos
    )

    # Registrar en historial de sesión para no repetir siempre los mismos al variar
    for n in jugada_6:
        st.session_state.historial_sugeridos.add(n)
    if len(st.session_state.historial_sugeridos) > 24:
        st.session_state.historial_sugeridos = set(list(st.session_state.historial_sugeridos)[-12:])

    franja_txt = "9 AM - 1 PM (foco 11–12 AM)" if turno_activo == "mañana" else "3 PM - 7 PM (foco 5–6 PM)"
    st.info(f"🎯 **Turno:** {turno_activo.upper()} ({franja_txt}) | **Variación #{st.session_state.var_idx + 1}** (fija al recargar)")

    if jugada_6:
        st.markdown("### 🏆 TU ALINEACIÓN DE 6 ANIMALITOS")
        st.success("  •  ".join([f"**{fmt_num(n)} {ANIMALITOS_DICT[n]}**" for n in jugada_6]))

        st.markdown("#### 🔍 Lectura interna de los 6 cupos:")
        for n in jugada_6:
            if n in base_ritmo:
                rol = "Ritmo semanal + cruce entre ruletas"
            elif n in base_golpe:
                rol = "Pulso en franja de golpe (11–12 / 5–6)"
            else:
                rol = "Rotación / oportunidad fresca"
            st.write(f"- **{fmt_num(n)} {ANIMALITOS_DICT[n]}** (Terminal `{obtener_terminal(n)}`) → *{rol}*")
    else:
        st.warning("Sin suficientes registros para armar la alineación.")

if __name__ == "__main__":
    main()
