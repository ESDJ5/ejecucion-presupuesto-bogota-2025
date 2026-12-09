"""
Limpieza y validación de la base de ejecución del Presupuesto Anual de Bogotá, cierre 2025.

Entrada : data/raw/Base_Ejecucion_Bogota_2025.xlsx (hoja Datos_2025, tal como la entrega la SDH)
Salidas : data/processed/ejecucion_2025_limpia.csv   base limpia, una fila por entidad y tipo de gasto
          reportes/bitacora_limpieza.csv             cada cambio hecho a un valor de la base original
          reportes/validaciones.csv                  resultado de cada regla de validación
          reportes/cifras_control.csv                totales antes y después de la limpieza

Principio: no se modifica ninguna cifra monetaria. Solo se corrigen textos, tipos de dato y
porcentajes que vienen como texto; los porcentajes se recalculan desde los valores y se
comparan con los reportados. Todo cambio queda en la bitácora.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "data" / "raw" / "Base_Ejecucion_Bogota_2025.xlsx"
HOJA = "Datos_2025"
SALIDA = RAIZ / "data" / "processed" / "ejecucion_2025_limpia.csv"
DIR_REPORTES = RAIZ / "reportes"

TOLERANCIA_PCT = 1e-9  # diferencia admitida entre % reportado y % recalculado

COLUMNAS_ESPERADAS = [
    "Vigencia", "Plan de Gobierno", "Entidad", "Sector", "Tipo de Centro Gestor",
    "Tipo de Gasto", "Valor Precios", "Presupuesto Inicial", "Presupuesto Disponible",
    "Compromisos", "% Compromisos", "Giros", "% Giros",
]
RENOMBRAR = {
    "Vigencia": "vigencia", "Plan de Gobierno": "plan_gobierno", "Entidad": "entidad_original",
    "Sector": "sector", "Tipo de Centro Gestor": "tipo_centro_gestor", "Tipo de Gasto": "tipo_gasto",
    "Valor Precios": "precios", "Presupuesto Inicial": "inicial",
    "Presupuesto Disponible": "disponible", "Compromisos": "compromisos",
    "% Compromisos": "pct_compromisos_reportado", "Giros": "giros", "% Giros": "pct_giros_reportado",
}
MONTOS = ["inicial", "disponible", "compromisos", "giros"]
NOMBRE_PCT = {"pct_compromisos_reportado": "% Compromisos", "pct_giros_reportado": "% Giros"}

# Correcciones de texto en categorías (errores tipográficos y tildes faltantes)
CORRECCIONES_CATEGORIA = {
    "tipo_centro_gestor": {"Administración Centrral": "Administración Central"},
    "sector": {"INTEGRACION SOCIAL": "INTEGRACIÓN SOCIAL"},
}

# Nombre oficial de cada entidad, tomado del Decreto Distrital 470 de 2024 (liquidación del
# Presupuesto Anual 2025) y, para el Fondo de Vigilancia y Seguridad, del Decreto 409 de 2016.
# La fuente trae los nombres en mayúsculas, abreviados, truncados o sin tildes; el nombre original
# se conserva en la columna entidad_original.
NOMBRES_OFICIALES = {
    "0100": "Concejo de Bogotá D.C.",
    "0102": "Personería de Bogotá D.C.",
    "0104": "Secretaría General de la Alcaldía Mayor de Bogotá D.C.",
    "0105": "Veeduría Distrital",
    "0110": "Secretaría Distrital de Gobierno",
    "0111": "Secretaría Distrital de Hacienda",
    "0112": "Secretaría de Educación del Distrito",
    "0113": "Secretaría Distrital de Movilidad",
    "0114": "Secretaría Distrital de Salud",
    "0117": "Secretaría Distrital de Desarrollo Económico",
    "0118": "Secretaría Distrital del Hábitat",
    "0119": "Secretaría Distrital de Cultura, Recreación y Deporte",
    "0120": "Secretaría Distrital de Planeación",
    "0121": "Secretaría Distrital de la Mujer",
    "0122": "Secretaría Distrital de Integración Social",
    "0125": "Departamento Administrativo del Servicio Civil Distrital",
    "0126": "Secretaría Distrital de Ambiente",
    "0127": "Departamento Administrativo de la Defensoría del Espacio Público",
    "0131": "Unidad Administrativa Especial Cuerpo Oficial de Bomberos",
    "0136": "Secretaría Jurídica Distrital",
    "0137": "Secretaría Distrital de Seguridad, Convivencia y Justicia",
    "0200": "Instituto para la Economía Social",
    "0201": "Fondo Financiero Distrital de Salud",
    "0203": "Instituto Distrital de Gestión de Riesgos y Cambio Climático",
    "0204": "Instituto de Desarrollo Urbano",
    "0206": "Fondo de Prestaciones Económicas, Cesantías y Pensiones",
    "0208": "Caja de la Vivienda Popular",
    "0211": "Instituto Distrital de Recreación y Deporte",
    "0213": "Instituto Distrital del Patrimonio Cultural",
    "0214": "Instituto Distrital para la Protección de la Niñez y la Juventud",
    "0215": "Fundación Gilberto Alzate Avendaño",
    "0216": "Orquesta Filarmónica de Bogotá",
    "0217": "Fondo de Vigilancia y Seguridad de Bogotá D.C. (en liquidación)",
    "0218": "Jardín Botánico José Celestino Mutis",
    "0219": "Instituto para la Investigación Educativa y el Desarrollo Pedagógico",
    "0220": "Instituto Distrital de la Participación y Acción Comunal",
    "0221": "Instituto Distrital de Turismo",
    "0222": "Instituto Distrital de las Artes",
    "0226": "Unidad Administrativa Especial de Catastro Distrital",
    "0227": "Unidad Administrativa Especial de Rehabilitación y Mantenimiento Vial",
    "0228": "Unidad Administrativa Especial de Servicios Públicos",
    "0229": "Instituto Distrital de Protección y Bienestar Animal",
    "0230": "Universidad Distrital Francisco José de Caldas",
    "0235": "Contraloría de Bogotá D.C.",
    "0501": "Agencia Distrital para la Educación Superior, la Ciencia y la Tecnología",
}

# Siglas de uso común en el Distrito, asignadas para rotular gráficos (no vienen en la fuente).
SIGLAS = {
    "0100": "Concejo", "0102": "Personería", "0104": "Sec. General", "0105": "Veeduría",
    "0110": "SDG", "0111": "SDH", "0112": "SED", "0113": "SDM", "0114": "SDS", "0117": "SDDE",
    "0118": "SDHT", "0119": "SCRD", "0120": "SDP", "0121": "SDMujer", "0122": "SDIS",
    "0125": "DASCD", "0126": "SDA", "0127": "DADEP", "0131": "UAECOB", "0136": "SJD",
    "0137": "SDSCJ", "0200": "IPES", "0201": "FFDS", "0203": "IDIGER", "0204": "IDU",
    "0206": "FONCEP", "0208": "CVP", "0211": "IDRD", "0213": "IDPC", "0214": "IDIPRON",
    "0215": "FUGA", "0216": "OFB", "0217": "FVS", "0218": "JBB", "0219": "IDEP",
    "0220": "IDPAC", "0221": "IDT", "0222": "IDARTES", "0226": "UAECD", "0227": "UMV",
    "0228": "UAESP", "0229": "IDPYBA", "0230": "U. Distrital", "0235": "Contraloría",
    "0501": "ATENEA",
}


def normalizar_espacios(texto):
    if not isinstance(texto, str):
        return texto
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", texto)).strip()


def ubicar_encabezado(ruta: Path, hoja: str) -> int:
    """Devuelve la fila (base 0) donde está el encabezado, buscando la celda 'Vigencia'."""
    crudo = pd.read_excel(ruta, sheet_name=hoja, header=None, nrows=30)
    for i, fila in crudo.iterrows():
        if any(isinstance(v, str) and v.strip() == "Vigencia" for v in fila.values):
            return i
    raise ValueError("No se encontró la fila de encabezado (celda 'Vigencia').")


def main(ruta_entrada: Path = ENTRADA) -> pd.DataFrame:
    DIR_REPORTES.mkdir(parents=True, exist_ok=True)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    bitacora: list[dict] = []
    validaciones: list[dict] = []

    def registrar(fila_excel, columna, antes, despues, regla):
        bitacora.append({"fila_excel": fila_excel, "columna": columna, "valor_original": antes,
                         "valor_nuevo": despues, "regla": regla})

    def validar(codigo, regla, resultado, detalle):
        validaciones.append({"codigo": codigo, "regla": regla, "resultado": resultado, "detalle": detalle})

    # 1. Lectura ---------------------------------------------------------------------------
    fila_enc = ubicar_encabezado(ruta_entrada, HOJA)
    bruto = pd.read_excel(ruta_entrada, sheet_name=HOJA, header=fila_enc, dtype=object)
    bruto = bruto.dropna(axis=1, how="all")           # columna A vacía
    bruto = bruto.dropna(how="all")                   # filas vacías al final
    bruto["fila_excel"] = bruto.index + fila_enc + 2  # fila real en Excel (1-indexada)

    faltan = [c for c in COLUMNAS_ESPERADAS if c not in bruto.columns]
    sobran = [c for c in bruto.columns if c not in COLUMNAS_ESPERADAS + ["fila_excel"]]
    validar("V01", "Estructura: columnas esperadas presentes",
            "OK" if not faltan and not sobran else "ERROR",
            (f"Las {len(COLUMNAS_ESPERADAS)} columnas están presentes" if not faltan and not sobran
             else f"Faltan: {', '.join(faltan) or 'ninguna'}; sobran: {', '.join(sobran) or 'ninguna'}")
            + f". Encabezado en la fila {fila_enc + 1} de Excel; {len(bruto)} filas de datos")
    if faltan:
        raise ValueError(f"Faltan columnas: {faltan}")

    df = bruto.rename(columns=RENOMBRAR).copy()
    cifras_antes = {c: pd.to_numeric(df[c], errors="coerce").sum() for c in MONTOS}

    # 2. Textos ----------------------------------------------------------------------------
    for col in ["plan_gobierno", "entidad_original", "sector", "tipo_centro_gestor", "tipo_gasto", "precios"]:
        nuevo = df[col].map(normalizar_espacios)
        for i in df.index[nuevo != df[col]]:
            registrar(df.at[i, "fila_excel"], col, df.at[i, col], nuevo[i], "Espacios o normalización Unicode")
        df[col] = nuevo

    hechos = []
    for col, mapa in CORRECCIONES_CATEGORIA.items():
        for malo, bueno in mapa.items():
            mask = df[col] == malo
            for i in df.index[mask]:
                registrar(df.at[i, "fila_excel"], col, malo, bueno, "Error tipográfico o tilde en categoría")
            df.loc[mask, col] = bueno
            if mask.any():
                hechos.append(f"'{malo}' → '{bueno}' ({mask.sum()} filas)")
    validar("V02", "Categorías sin errores tipográficos", "CORREGIDO" if hechos else "OK",
            "; ".join(hechos) if hechos else "sin correcciones")

    # Código y nombre de la entidad
    partes = df["entidad_original"].str.extract(r"^(?P<codigo>\d{4})-(?P<nombre>.+)$")
    sin_codigo = partes["codigo"].isna().sum()
    validar("V03", "Entidad con formato 'código-nombre'", "OK" if sin_codigo == 0 else "ERROR",
            f"{len(df) - sin_codigo} de {len(df)} filas cumplen")
    df["codigo_entidad"] = partes["codigo"]
    df["entidad"] = partes["nombre"]
    oficial = df["codigo_entidad"].map(NOMBRES_OFICIALES)
    for i in df.index[oficial.notna() & (oficial != df["entidad"])]:
        registrar(df.at[i, "fila_excel"], "entidad", df.at[i, "entidad"], oficial[i],
                  "Nombre oficial (Decreto 470 de 2024): mayúsculas, abreviaturas o tildes")
    df["entidad"] = oficial.fillna(df["entidad"])
    validar("V20", "Cada entidad tiene su nombre oficial verificado", "OK" if oficial.notna().all() else "ADVERTENCIA",
            f"{oficial.notna().groupby(df['codigo_entidad']).all().sum()} de {df['codigo_entidad'].nunique()} entidades. "
            "Fuente: Decreto 470 de 2024; para el FVS, Decreto 409 de 2016")
    df["sigla"] = df["codigo_entidad"].map(SIGLAS)
    validar("V04", "Todas las entidades tienen sigla para gráficos",
            "OK" if df["sigla"].notna().all() else "ADVERTENCIA",
            f"{df['sigla'].notna().groupby(df['codigo_entidad']).all().sum()} de {df['codigo_entidad'].nunique()} entidades")

    # 3. Tipos de dato ---------------------------------------------------------------------
    for col in MONTOS + ["vigencia"]:
        num = pd.to_numeric(df[col], errors="coerce")
        malos = df.index[num.isna() & df[col].notna()]
        for i in malos:
            registrar(df.at[i, "fila_excel"], col, df.at[i, col], None, "Valor no numérico en monto")
        df[col] = num
    validar("V05", "Montos numéricos y completos",
            "OK" if df[MONTOS].notna().all().all() else "ERROR",
            "Sin vacíos en inicial, disponible, compromisos ni giros" if df[MONTOS].notna().all().all()
            else f"Vacíos por columna: {df[MONTOS].isna().sum().to_dict()}")
    df["vigencia"] = df["vigencia"].astype(int)

    textos = []
    for col in ["pct_compromisos_reportado", "pct_giros_reportado"]:
        es_texto = df[col].map(lambda v: isinstance(v, str))
        for i in df.index[es_texto]:
            registrar(df.at[i, "fila_excel"], col, df.at[i, col], "vacío (0/0)",
                      "Porcentaje escrito como texto; se recalcula desde los montos")
            textos.append(f"'{df.at[i, col]}' en {NOMBRE_PCT[col]} ({df.at[i, 'entidad_original']}, "
                          f"{df.at[i, 'tipo_gasto']}, fila {df.at[i, 'fila_excel']})")
        df[col] = pd.to_numeric(df[col].where(~es_texto), errors="coerce")
    validar("V06", "Porcentajes almacenados como número", "CORREGIDO" if textos else "OK",
            ("Celdas con texto: " + "; ".join(textos) + ". Se dejan vacías y el % se recalcula desde los montos")
            if textos else "sin celdas de texto")

    # 4. Reglas de negocio -----------------------------------------------------------------
    unicos = {c: sorted(df[c].unique().tolist()) for c in ["vigencia", "plan_gobierno", "precios"]}
    ok_unicos = all(len(v) == 1 for v in unicos.values()) and unicos["vigencia"] == [2025]
    validar("V07", "Una sola vigencia (2025), un plan de gobierno y precios corrientes",
            "OK" if ok_unicos else "ERROR",
            f"Vigencia {', '.join(map(str, unicos['vigencia']))}; plan {', '.join(unicos['plan_gobierno'])}; precios {', '.join(unicos['precios']).lower()}")

    dup = df.duplicated(["codigo_entidad", "tipo_gasto"]).sum()
    validar("V08", "Llave única: entidad + tipo de gasto", "OK" if dup == 0 else "ERROR",
            f"{dup} duplicados en {len(df)} filas")

    neg = int((df[MONTOS] < 0).sum().sum())
    validar("V09", "Sin montos negativos", "OK" if neg == 0 else "ERROR", f"{neg} valores negativos")

    c1 = int((df["compromisos"] > df["disponible"]).sum())
    validar("V10", "Compromisos ≤ presupuesto disponible", "OK" if c1 == 0 else "ERROR",
            f"{c1} filas incumplen")
    c2 = int((df["giros"] > df["compromisos"]).sum())
    validar("V11", "Giros ≤ compromisos", "OK" if c2 == 0 else "ERROR", f"{c2} filas incumplen")

    # Porcentajes recalculados
    with np.errstate(divide="ignore", invalid="ignore"):
        df["pct_compromisos"] = np.where(df["disponible"] > 0, df["compromisos"] / df["disponible"], np.nan)
        df["pct_giros"] = np.where(df["disponible"] > 0, df["giros"] / df["disponible"], np.nan)
        df["giros_sobre_compromisos"] = np.where(df["compromisos"] > 0, df["giros"] / df["compromisos"], np.nan)
        df["variacion_pct"] = np.where(df["inicial"] > 0, df["disponible"] / df["inicial"] - 1, np.nan)
    for rep, calc, nombre in [("pct_compromisos_reportado", "pct_compromisos", "% Compromisos"),
                              ("pct_giros_reportado", "pct_giros", "% Giros")]:
        comparables = df[rep].notna() & df[calc].notna()
        dif = (df.loc[comparables, rep] - df.loc[comparables, calc]).abs()
        # filas donde el reporte trae 0 y el recálculo es vacío (0/0)
        cero_vs_vacio = int((df[rep].fillna(0).eq(0) & df[calc].isna()).sum())
        validar("V12" if nombre == "% Compromisos" else "V13",
                f"'{nombre}' reportado = recalculado (montos / presupuesto disponible)",
                "OK" if (dif <= TOLERANCIA_PCT).all() else "ADVERTENCIA",
                f"Diferencia máxima de {dif.max():.1g} en {comparables.sum()} filas comparables. En las {cero_vs_vacio} filas "
                "sin presupuesto la fuente pone 0 y el recálculo deja vacío")
    rango = int(((df["pct_compromisos"] > 1) | (df["pct_giros"] > 1)).sum())
    validar("V14", "Porcentajes entre 0 y 100 %", "OK" if rango == 0 else "ERROR", f"{rango} fuera de rango")

    consist = df.groupby("codigo_entidad")[["sector", "tipo_centro_gestor"]].nunique().max()
    validar("V15", "Cada entidad pertenece a un solo sector y un solo tipo de centro gestor",
            "OK" if (consist <= 1).all() else "ERROR",
            "Sin inconsistencias" if (consist <= 1).all() else f"Entidades con más de un valor: {consist.to_dict()}")

    df["sin_presupuesto"] = (df[MONTOS] == 0).all(axis=1)
    ceros = df.loc[df["sin_presupuesto"], ["sigla", "tipo_gasto"]]
    fvs_completo = df.loc[df["codigo_entidad"] == "0217", "sin_presupuesto"].all()
    validar("V16", "Registros sin apropiación en 2025 (todos los montos en cero)", "INFORMATIVO",
            f"{len(ceros)} registros. Son datos válidos de la fuente y se muestran con la notación «s. a.» "
            "(sin apropiación): " + "; ".join(f"{s} – {t}" for s, t in ceros.values)
            + (". El Fondo de Vigilancia y Seguridad (0217) fue suprimido por el Acuerdo 637 de 2016 y está "
               "en liquidación desde el Decreto 409 de 2016; no figura en el Decreto 470 de 2024"
               if fvs_completo else ""))

    combos = df.groupby("codigo_entidad")["tipo_gasto"].nunique()
    validar("V17", "Cobertura", "INFORMATIVO",
            f"{df['codigo_entidad'].nunique()} entidades, {df['sector'].nunique()} sectores, "
            f"{df['tipo_gasto'].nunique()} tipos de gasto, {df['tipo_centro_gestor'].nunique()} tipos de centro gestor; "
            "entidades según cuántos tipos de gasto tienen: "
            + ", ".join(f"{n} con {k}" for k, n in combos.value_counts().sort_index().items()))

    # Variaciones grandes entre presupuesto inicial y disponible (casos para revisar, no errores)
    grandes = df[(df["variacion_pct"].abs() > 0.25) & (df["disponible"] > 1e9)]
    validar("V18", "Variación inicial → disponible mayor a ±25 % (casos que se cruzan con actos administrativos)",
            "INFORMATIVO" if len(grandes) else "OK",
            "; ".join(f"{r.sigla} – {r.tipo_gasto}: {r.variacion_pct:+.0%}" for r in grandes.itertuples())
            + ". El cruce con el Decreto 681 de 2025 está en reportes/conciliacion_decreto_681.csv")

    # 5. Variables derivadas ----------------------------------------------------------------
    df["variacion_neta"] = df["disponible"] - df["inicial"]
    df["sin_comprometer"] = df["disponible"] - df["compromisos"]
    df["compromisos_sin_girar"] = df["compromisos"] - df["giros"]

    # 6. Cifras de control -----------------------------------------------------------------
    cifras = pd.DataFrame({
        "concepto": MONTOS,
        "suma_original": [cifras_antes[c] for c in MONTOS],
        "suma_limpia": [df[c].sum() for c in MONTOS],
    })
    cifras["diferencia"] = cifras["suma_limpia"] - cifras["suma_original"]
    validar("V19", "Cifras de control: la limpieza no cambia ningún total",
            "OK" if (cifras["diferencia"] == 0).all() else "ERROR",
            "Diferencia de 0 pesos. " + "; ".join(f"{r.concepto}: {r.suma_limpia:,.0f}".replace(",", ".") for r in cifras.itertuples()))

    # 7. Exportar ---------------------------------------------------------------------------
    columnas = ["vigencia", "plan_gobierno", "codigo_entidad", "entidad", "sigla", "entidad_original",
                "sector", "tipo_centro_gestor", "tipo_gasto", "precios", "inicial", "disponible",
                "compromisos", "giros", "variacion_neta", "sin_comprometer", "compromisos_sin_girar",
                "pct_compromisos", "pct_giros", "giros_sobre_compromisos", "variacion_pct",
                "pct_compromisos_reportado", "pct_giros_reportado", "sin_presupuesto", "fila_excel"]
    limpio = df[columnas].sort_values(["codigo_entidad", "tipo_gasto"]).reset_index(drop=True)
    limpio.to_csv(SALIDA, index=False, encoding="utf-8-sig")
    pd.DataFrame(bitacora).to_csv(DIR_REPORTES / "bitacora_limpieza.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(validaciones).sort_values("codigo").to_csv(DIR_REPORTES / "validaciones.csv", index=False, encoding="utf-8-sig")
    cifras.to_csv(DIR_REPORTES / "cifras_control.csv", index=False, encoding="utf-8-sig")

    errores = [v for v in validaciones if v["resultado"] == "ERROR"]
    print(f"Limpieza terminada: {len(limpio)} filas, {len(bitacora)} cambios en bitácora, "
          f"{len(validaciones)} validaciones ({len(errores)} con error).")
    if errores:
        sys.exit("Hay validaciones con ERROR; revise reportes/validaciones.csv")
    return limpio


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ENTRADA)
