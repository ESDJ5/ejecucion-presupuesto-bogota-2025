"""
Construye el tablero interactivo: una sola página HTML sin dependencias externas.

Entradas : data/processed/ejecucion_2025_limpia.csv, reportes/validaciones.csv,
           reportes/bitacora_limpieza.csv, reportes/conciliacion_*.csv, src/plantilla_tablero.html
Salida   : docs/index.html (lista para GitHub Pages o para abrir en cualquier navegador)

Los datos se incrustan como JSON dentro de la página. Toda la agregación y los filtros
se calculan en el navegador a partir de las 104 filas, así que la página funciona sin servidor.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PLANTILLA = RAIZ / "src" / "plantilla_tablero.html"
SALIDA = RAIZ / "docs" / "index.html"

# Cifras oficiales para conciliar (ver documentacion/validacion_datos.md, sección de cifras de control)
FUENTES = [
    {"concepto": "Presupuesto inicial", "campo": "inicial", "oficial": 38_432_743_135_000, "redondeo": 1,
     "fuente": "Acuerdo 940 de 2024 y Decreto 470 de 2024: $38.432.743.135.000",
     "url": "https://www.alcaldiabogota.gov.co/sisjur/normas/Norma1.jsp?i=170978"},
    {"concepto": "Presupuesto disponible", "campo": "disponible", "oficial": 37_400_000_000_000, "redondeo": 1e11,
     "fuente": "Boletín SDH, diciembre de 2025: «37,4 billones» (su Cuadro 1 suma 37.319 mil millones)",
     "url": "https://observatoriofiscal.shd.gov.co/sites/default/files/documentos_analisis/Boletines/Presupuesto/Boletin_Presupuesto_diciembre_2025.pdf"},
    {"concepto": "Compromisos", "campo": "compromisos", "oficial": 36_257_000_000_000, "redondeo": 1e9,
     "fuente": "Boletín SDH, diciembre de 2025: 36.257 mil millones (97,0 %)",
     "url": "https://observatoriofiscal.shd.gov.co/sites/default/files/documentos_analisis/Boletines/Presupuesto/Boletin_Presupuesto_diciembre_2025.pdf"},
    {"concepto": "Giros", "campo": "giros", "oficial": 32_766_000_000_000, "redondeo": 1e9,
     "fuente": "Boletín SDH, diciembre de 2025: 32.766 mil millones (87,7 %)",
     "url": "https://observatoriofiscal.shd.gov.co/sites/default/files/documentos_analisis/Boletines/Presupuesto/Boletin_Presupuesto_diciembre_2025.pdf"},
]


def main() -> Path:
    df = pd.read_csv(RAIZ / "data" / "processed" / "ejecucion_2025_limpia.csv", dtype={"codigo_entidad": str})
    validaciones = pd.read_csv(RAIZ / "reportes" / "validaciones.csv")
    bitacora = pd.read_csv(RAIZ / "reportes" / "bitacora_limpieza.csv")
    conc_boletin = pd.read_csv(RAIZ / "reportes" / "conciliacion_boletin_sdh.csv")
    conc_decreto = pd.read_csv(RAIZ / "reportes" / "conciliacion_decreto_681.csv", dtype={"codigo_entidad": str})

    # Conciliación con fuentes oficiales: si no cuadra, se detiene la construcción
    control = []
    for f in FUENTES:
        base = float(df[f["campo"]].sum())
        if round(base / f["redondeo"]) != round(f["oficial"] / f["redondeo"]):
            raise SystemExit(f"{f['concepto']}: la base ({base:,.0f}) no cuadra con la fuente oficial ({f['oficial']:,.0f})")
        control.append({"concepto": f["concepto"], "base": base, "fuente": f["fuente"], "url": f["url"]})

    columnas = ["codigo_entidad", "sigla", "entidad", "sector", "tipo_centro_gestor", "tipo_gasto",
                "inicial", "disponible", "compromisos", "giros", "sin_presupuesto"]
    filas = df[columnas].to_dict(orient="records")
    for r in filas:
        for k in ["inicial", "disponible", "compromisos", "giros"]:
            r[k] = int(r[k])
        r["sin_presupuesto"] = bool(r["sin_presupuesto"])

    resumen_bitacora = (bitacora.groupby(["regla", "columna"]).size().reset_index(name="cambios")
                        .sort_values("cambios", ascending=False))
    nombres_col = {"tipo_centro_gestor": "Tipo de centro gestor", "entidad": "Entidad", "sector": "Sector",
                   "pct_compromisos_reportado": "% Compromisos"}
    resumen_bitacora["columna"] = resumen_bitacora["columna"].map(lambda c: nombres_col.get(c, c))

    generado = datetime.now(ZoneInfo("America/Bogota")).strftime("%Y-%m-%d %H:%M")
    datos = {
        "meta": {
            "subtitulo": (f"Gastos del Presupuesto Anual en pesos corrientes. {df['codigo_entidad'].nunique()} entidades y "
                          f"{len(df)} registros (entidad × tipo de gasto). Fuente: Secretaría Distrital de Hacienda, "
                          "Consolidado Histórico de Ejecuciones."),
            "pie": (f"Generado automáticamente el {generado} (hora de Bogotá) con src/ejecutar.py a partir de "
                    "data/raw/Base_Ejecucion_Bogota_2025.xlsx. Código y metodología en el repositorio del proyecto."),
        },
        "filas": filas,
        "validaciones": validaciones.fillna("").to_dict(orient="records"),
        "bitacora": resumen_bitacora.to_dict(orient="records"),
        "control": control,
        "conc_boletin": conc_boletin.to_dict(orient="records"),
        "conc_decreto": conc_decreto[["codigo_entidad", "sigla", "tipo_gasto", "reduccion", "variacion_neta",
                                      "otros_movimientos", "resultado", "fuente"]].to_dict(orient="records"),
    }
    incrustado = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = PLANTILLA.read_text(encoding="utf-8").replace("/*__DATOS__*/", incrustado)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(html, encoding="utf-8")
    print(f"Tablero escrito en {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size / 1024:.0f} KB)")
    return SALIDA


if __name__ == "__main__":
    main()
