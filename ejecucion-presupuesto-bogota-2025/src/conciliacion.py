"""
Concilia la base limpia con dos fuentes oficiales externas.

1. Decreto Distrital 681 de 2025 (reducción del Presupuesto Anual 2025):
   compara la variación neta de cada entidad y tipo de gasto con la reducción que ordenó el decreto.
   Referencia: data/referencia/decreto_681_2025_reducciones.csv
   Salida    : reportes/conciliacion_decreto_681.csv

2. Boletín de presupuesto de diciembre de 2025 del Observatorio Fiscal de la SDH (Cuadro 1):
   reagrupa la base como lo hace el boletín y compara apropiación, compromisos y giros.
   Referencia: data/referencia/boletin_sdh_dic2025_cuadro1.csv (miles de millones)
   Salida    : reportes/conciliacion_boletin_sdh.csv
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BASE = RAIZ / "data" / "processed" / "ejecucion_2025_limpia.csv"
REF = RAIZ / "data" / "referencia"
REPORTES = RAIZ / "reportes"
URL_DECRETO = "https://www.alcaldiabogota.gov.co/sisjur/normas/Norma1.jsp?i=192030"
URL_BOLETIN = ("https://observatoriofiscal.shd.gov.co/sites/default/files/documentos_analisis/Boletines/"
               "Presupuesto/Boletin_Presupuesto_diciembre_2025.pdf")


def decreto_681(df: pd.DataFrame) -> pd.DataFrame:
    ref = pd.read_csv(REF / "decreto_681_2025_reducciones.csv", dtype={"codigo_entidad": str})
    m = ref.merge(df[["codigo_entidad", "tipo_gasto", "sigla", "entidad", "inicial", "disponible", "variacion_neta"]],
                  on=["codigo_entidad", "tipo_gasto"], how="left")
    m["otros_movimientos"] = m["variacion_neta"] + m["reduccion"]

    # Traslados dentro de la misma entidad: si lo que sobra en un tipo de gasto aparece igual, con signo
    # contrario, como variación de otro tipo de gasto de la misma entidad, se marca como traslado.
    def explicar(r) -> str:
        if abs(r.otros_movimientos) < 1:
            return "Coincide al peso: la variación se explica solo por el decreto"
        otras = df[(df["codigo_entidad"] == r.codigo_entidad) & (df["tipo_gasto"] != r.tipo_gasto)]
        par = otras[(otras["variacion_neta"] + r.otros_movimientos).abs() < 1]
        if len(par):
            return f"Coincide si se suma un traslado a {par.iloc[0].tipo_gasto.lower()} de la misma entidad"
        signo = "adiciones" if r.otros_movimientos > 0 else "reducciones o suspensiones"
        return f"Además del decreto hubo otras {signo} por {abs(r.otros_movimientos) / 1e9:,.1f} mil millones".replace(",", "§").replace(".", ",").replace("§", ".")

    m["resultado"] = m.apply(explicar, axis=1)
    m["fuente"] = URL_DECRETO
    return m


def agrupar_como_boletin(df: pd.DataFrame) -> pd.DataFrame:
    deuda = df["tipo_gasto"] == "Servicio de la deuda"
    ud = df["codigo_entidad"] == "0230"
    grupos = {
        "Movilidad": ~deuda & (df["sector"] == "MOVILIDAD"),
        "Educación": ~deuda & (df["sector"] == "EDUCACIÓN") & ~ud,
        "Salud": ~deuda & (df["sector"] == "SALUD"),
        "Integración social": ~deuda & (df["sector"] == "INTEGRACIÓN SOCIAL"),
        "Servicio de la deuda": deuda,
    }
    filas = []
    usados = pd.Series(False, index=df.index)
    for nombre, mask in grupos.items():
        usados |= mask
        filas.append({"agrupacion": nombre, **(df.loc[mask, ["disponible", "compromisos", "giros"]].sum() / 1e9).to_dict()})
    # La base no permite separar los Fondos de Desarrollo Local: están dentro de las transferencias de Hacienda
    filas.append({"agrupacion": "Fondos de Desarrollo Local y otros sectores",
                  **(df.loc[~usados, ["disponible", "compromisos", "giros"]].sum() / 1e9).to_dict()})
    filas.append({"agrupacion": "Total", **(df[["disponible", "compromisos", "giros"]].sum() / 1e9).to_dict()})
    return pd.DataFrame(filas).rename(columns={"disponible": "base_apropiacion", "compromisos": "base_compromisos",
                                               "giros": "base_giros"})


def boletin(df: pd.DataFrame) -> pd.DataFrame:
    ref = pd.read_csv(REF / "boletin_sdh_dic2025_cuadro1.csv")
    ref = ref.replace({"agrupacion": {"Fondos de Desarrollo Local": "Fondos de Desarrollo Local y otros sectores",
                                      "Otros sectores": "Fondos de Desarrollo Local y otros sectores"}})
    ref = ref.groupby("agrupacion", sort=False, as_index=False).sum()
    ref = ref.rename(columns={"apropiacion_mm": "boletin_apropiacion", "compromisos_mm": "boletin_compromisos",
                              "giros_mm": "boletin_giros"})
    m = agrupar_como_boletin(df).merge(ref, on="agrupacion", how="left")
    for c in ["apropiacion", "compromisos", "giros"]:
        m[f"dif_{c}"] = m[f"boletin_{c}"] - m[f"base_{c}"].round(0)
    m["coincide"] = (m[["dif_apropiacion", "dif_compromisos", "dif_giros"]].abs() <= 1).all(axis=1)
    m["fuente"] = URL_BOLETIN
    return m


def main() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(BASE, dtype={"codigo_entidad": str})
    d681 = decreto_681(df)
    bol = boletin(df)
    d681.to_csv(REPORTES / "conciliacion_decreto_681.csv", index=False, encoding="utf-8-sig")
    bol.to_csv(REPORTES / "conciliacion_boletin_sdh.csv", index=False, encoding="utf-8-sig")
    exactas = (d681["otros_movimientos"].abs() < 1).sum()
    print(f"Conciliación: {exactas} de {len(d681)} reducciones del Decreto 681 coinciden al peso; "
          f"{bol['coincide'].sum()} de {len(bol)} agrupaciones del boletín coinciden.")
    return d681, bol


if __name__ == "__main__":
    main()
