"""
Indicadores de ejecución y cifras de los tres hallazgos de la nota técnica.

Entrada : data/processed/ejecucion_2025_limpia.csv (sale de src/limpieza.py)
Salida  : reportes/indicadores.json

Todas las cifras de la nota técnica y de los textos fijos del tablero salen de este archivo,
de modo que si cambia la base, cambian solas.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "data" / "processed" / "ejecucion_2025_limpia.csv"
SALIDA = RAIZ / "reportes" / "indicadores.json"
MONTOS = ["inicial", "disponible", "compromisos", "giros"]
LIMITE_RESERVAS = {"Funcionamiento": 0.04, "Inversión directa": 0.20}  # art. 62 Decreto 714/1996


def resumen(df: pd.DataFrame) -> dict:
    s = df[MONTOS].sum()
    return {
        "inicial": float(s.inicial),
        "disponible": float(s.disponible),
        "compromisos": float(s.compromisos),
        "giros": float(s.giros),
        "variacion_neta": float(s.disponible - s.inicial),
        "sin_comprometer": float(s.disponible - s.compromisos),
        "compromisos_sin_girar": float(s.compromisos - s.giros),
        "pct_compromisos": float(s.compromisos / s.disponible) if s.disponible else None,
        "pct_giros": float(s.giros / s.disponible) if s.disponible else None,
        "giros_sobre_compromisos": float(s.giros / s.compromisos) if s.compromisos else None,
        "variacion_pct": float(s.disponible / s.inicial - 1) if s.inicial else None,
    }


def por(df: pd.DataFrame, col: str) -> dict:
    return {k: resumen(g) for k, g in df.groupby(col)}


def main() -> dict:
    df = pd.read_csv(ENTRADA, dtype={"codigo_entidad": str})
    total = resumen(df)
    tipo = por(df, "tipo_gasto")
    propio = resumen(df[df["tipo_gasto"].isin(["Funcionamiento", "Inversión directa"])])

    # Hallazgo 1: brecha entre comprometer y girar
    sin_girar_inv = tipo["Inversión directa"]["compromisos_sin_girar"]
    h1 = {
        "pct_compromisos": total["pct_compromisos"],
        "pct_giros": total["pct_giros"],
        "compromisos_sin_girar": total["compromisos_sin_girar"],
        "sin_girar_sobre_compromisos": total["compromisos_sin_girar"] / total["compromisos"],
        "participacion_inversion_en_sin_girar": sin_girar_inv / total["compromisos_sin_girar"],
        "inversion_pct_compromisos": tipo["Inversión directa"]["pct_compromisos"],
        "inversion_pct_giros": tipo["Inversión directa"]["pct_giros"],
        "propio_pct_giros": propio["pct_giros"],
        "transferencias_pct_giros": tipo["Transferencias"]["pct_giros"],
    }

    # Hallazgo 2: concentración del rezago por entidad
    ent = (df.groupby(["codigo_entidad", "sigla", "entidad", "sector"])[MONTOS].sum().reset_index())
    ent["compromisos_sin_girar"] = ent["compromisos"] - ent["giros"]
    ent["pct_giros"] = ent["giros"] / ent["disponible"]
    ent = ent.sort_values("compromisos_sin_girar", ascending=False)
    top5 = ent.head(5)
    inv = df[df["tipo_gasto"] == "Inversión directa"].copy()
    inv = inv[inv["disponible"] > 0]
    inv["ratio_rezago"] = inv["compromisos_sin_girar"] / inv["disponible"]
    idu_inv = inv[inv["sigla"] == "IDU"].iloc[0]
    h2 = {
        "top5": [
            {"sigla": r.sigla, "entidad": r.entidad, "compromisos_sin_girar": float(r.compromisos_sin_girar),
             "pct_giros": float(r.pct_giros)} for r in top5.itertuples()
        ],
        "top1_participacion": float(top5.iloc[0].compromisos_sin_girar / total["compromisos_sin_girar"]),
        "top5_participacion": float(top5.compromisos_sin_girar.sum() / total["compromisos_sin_girar"]),
        "idu_inversion_disponible": float(idu_inv.disponible),
        "idu_inversion_pct_giros": float(idu_inv.pct_giros),
        "entidades_inversion_sobre_20": int((inv["ratio_rezago"] > 0.20).sum()),
        "entidades_con_inversion": int(len(inv)),
        "ratio_inversion_agregado": tipo["Inversión directa"]["compromisos_sin_girar"] / tipo["Inversión directa"]["disponible"],
        "ratio_funcionamiento_agregado": tipo["Funcionamiento"]["compromisos_sin_girar"] / tipo["Funcionamiento"]["disponible"],
        "limites_art62": LIMITE_RESERVAS,
    }

    # Hallazgo 3: lo que no se ejecutó (programación)
    no_ejecutado = total["inicial"] - total["compromisos"]
    sc_tipo = {k: v["sin_comprometer"] for k, v in tipo.items()}
    ud = df[(df["sigla"] == "U. Distrital") & (df["tipo_gasto"] == "Inversión directa")].iloc[0]
    h3 = {
        "inicial_menos_compromisos": no_ejecutado,
        "inicial_menos_compromisos_pct": no_ejecutado / total["inicial"],
        "variacion_neta": total["variacion_neta"],
        "variacion_pct": total["variacion_pct"],
        "sin_comprometer": total["sin_comprometer"],
        "sin_comprometer_por_tipo": sc_tipo,
        "deuda_pct_compromisos": tipo["Servicio de la deuda"]["pct_compromisos"],
        "reduccion_decreto_681_2025": 1555525639856.0,  # Decreto Distrital 681 de 2025, arts. 1 y 2
        "ud_inversion": {
            "inicial": float(ud.inicial), "disponible": float(ud.disponible),
            "variacion_pct": float(ud.variacion_pct), "pct_compromisos": float(ud.pct_compromisos),
            "pct_giros": float(ud.pct_giros),
        },
    }

    salida = {
        "total": total,
        "por_tipo_gasto": tipo,
        "funcionamiento_mas_inversion": propio,
        "por_sector": por(df, "sector"),
        "por_tipo_centro_gestor": por(df, "tipo_centro_gestor"),
        "hallazgo_1": h1,
        "hallazgo_2": h2,
        "hallazgo_3": h3,
    }
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Indicadores escritos en {SALIDA.relative_to(RAIZ)}")
    return salida


if __name__ == "__main__":
    main()
