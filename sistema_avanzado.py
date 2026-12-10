import streamlit as st
import pandas as pd
import re
import random
from collections import Counter
from datetime import datetime, timedelta

st.set_page_config(page_title="Mega Polla V5.2 - Ancla y Rotación", page_icon="🧠", layout="centered")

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

def calcular_scores(df_comb, hoy, turno, detonantes_hoy):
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

    # Ventana horaria del turno (foco en 11-12 AM / 5-6 PM)
    horas_turno = [9, 10, 11, 12, 13] if turno == "mañana" else [15, 16, 17, 18, 19]
    horas_golpe = [11, 12] if turno == "mañana" else [17, 18]

    df_rec = df_comb[df_comb["fecha_dt"] >= pd.to_datetime(hoy) - timedelta(days=15)]
    conteo_turno = Counter(df_rec[df_rec["hora_num"].isin(horas_turno)]["numero"])
    conteo_golpe = Counter(df_rec[df_rec["hora_num"].isin(horas_golpe)]["numero"])

    # Jalada histórica tras detonante (8 AM o 2 PM)
    jalada_pts = Counter()
    hora_det = 8 if turno == "mañana" else 14
    if detonantes_hoy:
        for _, grupo in df_comb.groupby("fecha_dt"):
            mapa_h = grupo.set_index("hora_num")["numero"].to_dict()
            if hora_det in mapa_h and mapa_h[hora_det] in detonantes_hoy:
                for h in horas_turno:
                    if h in mapa_h:
                        jalada_pts[mapa_h[h]] += 1.0

    scores = {}
    for n in ANIMALITOS_DICT:
        c_sem = conteo_sem.get(n, 0)
        c_lot = loterias_por_num.get(n, 0)
        c_tur = conteo_turno.get(n, 0)
        c_gol = conteo_golpe.get(n, 0)
        c_jal = jalada_pts.get(n, 0.0)

        # Evita casarse con números ya saturados (>6 salidas en la semana)
        penal_sat = 0.55 if c_sem >= 6 else 1.0
        bono_cruce = 1.25 if c_lot >= 2 else 1.0

        base = (
            1.0
            + min(c_sem, 5) * 1.5
            + c_tur * 0.9
            + c_gol * 1.4
            + c_jal * 2.2
        ) * penal_sat * bono_cruce

        scores[n] = round(base, 2)

    return scores

def armar_jugada_ancla_rotacion(df_g, df_l, df_r, hoy, turno, var_idx, historial_rotados):
    df_comb = pd.concat([df_g, df_l, df_r], ignore_index=True)
    if df_comb.empty:
        return [], [], [], []

    hoy_str = hoy.strftime("%d/%m/%Y")
    hora_det = 8 if turno == "mañana" else 14
    detonantes_hoy = df_comb[(df_comb["fecha"] == hoy_str) & (df_comb["hora_num"] == hora_det)]["numero"].tolist()

    scores = calcular_scores(df_comb, hoy, turno, detonantes_hoy)

    # Semilla fija por fecha + turno + var_idx para que no cambie sola al recargar
    rng = random.Random(f"{hoy.strftime('%Y%m%d')}-{turno}-v{var_idx}")

    # 1. Seleccionar 3 anclas con criterio probabilístico ponderado (no rígido, pero con peso alto)
    candidatos_ancla = list(ANIMALITOS_DICT.keys())
    anclas = []
    for _ in range(3):
        pesos_a = [max(0.2, scores[n] ** 1.35) for n in candidatos_ancla]
        pick = rng.choices(candidatos_ancla, weights=pesos_a, k=1)[0]
        anclas.append(pick)
        candidatos_ancla.remove(pick)

    # 2. Seleccionar 3 variables rotando sobre el resto, penalizando los ya rotados en la sesión
    candidatos_rot = [n for n in ANIMALITOS_DICT.keys() if n not in anclas]
    rotados = []
    for _ in range(3):
        pesos_r = []
        for n in candidatos_rot:
            peso = max(0.2, scores[n])
            if n in historial_rotados:
                peso *= 0.2
            pesos_r.append(peso)
        pick = rng.choices(candidatos_rot, weights=pesos_r, k=1)[0]
        rotados.append(pick)
        candidatos_rot.remove(pick)

    jugada_6 = anclas + rotados
    return jugada_6, anclas, rotados, detonantes_hoy

def main():
    st.title("🧠 Mega Polla V5.2 · Ancla + Rotación")
    st.caption("Arranque por corte de 8 AM / 2 PM · 3 Anclas con criterio + 3 Rotación")

    if "turno_manual" not in st.session_state:
        st.session_state.turno_manual = None
    if "var_idx" not in st.session_state:
        st.session_state.var_idx = 0
    if "historial_rotados" not in st.session_state:
        st.session_state.historial_rotados = set()

    with st.spinner("Cargando pizarras de Granjita, Lotto y Ruleta..."):
        df_g = cargar_hoja(GRANJITA_ID, "Granjita")
        df_l = cargar_hoja(LOTTO_ID, "Lotto")
        df_r = cargar_hoja(RULETA_ID, "Ruleta")

    if df_g.empty or df_l.empty or df_r.empty:
        st.error("No se pudieron cargar las hojas.")
        return

    ahora = datetime.now()
    hoy = ahora.date()
    hora_actual = ahora.hour

    st.markdown(f"### 📅 {DIAS[hoy.weekday()]} {hoy.strftime('%d/%m/%Y')}")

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
        if st.button("🎲 Variar Jugada (Rota 3)"):
            st.session_state.var_idx += 1
            st.rerun()

    jugada_6, anclas, rotados, detonantes = armar_jugada_ancla_rotacion(
        df_g, df_l, df_r, hoy, turno_activo,
        st.session_state.var_idx, st.session_state.historial_rotados
    )

    for n in rotados:
        st.session_state.historial_rotados.add(n)
    if len(st.session_state.historial_rotados) > 18:
        st.session_state.historial_rotados = set(list(st.session_state.historial_rotados)[-9:])

    hora_corte = "8:00 AM" if turno_activo == "mañana" else "2:00 PM"
    if detonantes:
        det_txt = " | ".join([f"{fmt_num(d)} {ANIMALITOS_DICT[d]}" for d in detonantes])
        st.success(f"✅ **Turno {turno_activo.upper()} activo** · Corte {hora_corte} cargado: {det_txt}")
    else:
        st.warning(f"⏳ Aún no has cargado el corte de las **{hora_corte}** de hoy. Al cargarlo y dar **Recargar Datos**, se activa el arranque real del turno.")

    if jugada_6:
        st.markdown(f"### 🏆 ALINEACIÓN ACTIVA · Variación #{st.session_state.var_idx + 1}")
        st.info("  •  ".join([f"**{fmt_num(n)} {ANIMALITOS_DICT[n]}**" for n in jugada_6]))

        st.markdown("**⚓ 3 Anclas (Base con peso probabilístico):**")
        st.write(", ".join([f"**{fmt_num(n)} {ANIMALITOS_DICT[n]}** (T{obtener_terminal(n)})" for n in anclas]))

        st.markdown("**🔄 3 en Rotación (Variación controlada):**")
        st.write(", ".join([f"**{fmt_num(n)} {ANIMALITOS_DICT[n]}** (T{obtener_terminal(n)})" for n in rotados]))

if __name__ == "__main__":
    main()
