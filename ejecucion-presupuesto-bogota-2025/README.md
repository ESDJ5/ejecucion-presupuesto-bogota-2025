# Ejecución del Presupuesto Anual de Bogotá · cierre 2025

Prueba técnica para la Subdirección de Gestión de la Información Presupuestal (Dirección Distrital de Presupuesto, SDH).
Autor: Edward Steven Daza Jiménez.

## Entregables

| Lo que pide la prueba | Dónde está |
| --- | --- |
| Enlace a la herramienta | https://esdj5.github.io/ejecucion-presupuesto-bogota-2025/ (sin internet: abrir `docs/index.html`) |
| Código fuente reproducible | carpeta `src/` |
| Instrucciones de ejecución | sección «Cómo ejecutarlo» |
| Nota técnica (1 página, 3 hallazgos) | `nota_tecnica.pdf` |
| Declaración de uso de IA | `DECLARACION_IA.md` |

El tablero es una sola página HTML generada con Python desde el Excel original. No necesita servidor. Tiene filtros por sector, tipo de centro gestor y tipo de gasto; el recorrido del presupuesto (inicial → disponible → compromisos → giros); el rezago por entidad frente al límite de reservas del art. 62 del Decreto 714 de 1996; la conciliación con fuentes oficiales, y un anexo con las validaciones y la bitácora de limpieza.

## Cómo ejecutarlo

Requiere Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate          # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/ejecutar.py
```

Tarda unos segundos y vuelve a generar todo desde el Excel: la base limpia, los reportes, el tablero (`docs/index.html`) y la nota técnica (`nota_tecnica.pdf`). Si alguna validación da error, se detiene. Para otra vigencia, basta reemplazar el Excel de `data/raw/` y volver a ejecutar.

## Qué hay en cada carpeta

```
data/raw/          Excel original de la SDH, sin modificar
data/referencia/   cifras oficiales para conciliar (Decreto 681 de 2025 y boletín de la SDH)
data/processed/    base limpia (CSV)
src/               código, en orden: limpieza → indicadores → conciliacion → construir_tablero → nota_tecnica
reportes/          validaciones, bitácora de limpieza, conciliaciones, indicadores y figura de la nota
docs/index.html    el tablero (lo que se publica en GitHub Pages)
```

## Método en breve

- **Definiciones.** El Excel recibido no trae hoja de definiciones, así que se usaron las de los informes de ejecución de la SDH: disponible = apropiación vigente − suspensiones; giros = autorizaciones de giro; sin girar = compromisos − giros; sin comprometer = disponible − compromisos.
- **Limpieza.** 155 cambios de texto y tipo de dato (nombres oficiales de las entidades según el Decreto 470 de 2024, tildes, errores tipográficos y un «0%» guardado como texto). No cambió ninguna cifra monetaria. Cada cambio está en `reportes/bitacora_limpieza.csv`.
- **Validación.** 20 reglas automáticas, sin errores (`reportes/validaciones.csv`). Los totales antes y después de la limpieza difieren en 0 pesos.
- **Conciliación.** El presupuesto inicial coincide al peso con el Acuerdo 940 de 2024. De 13 reducciones del Decreto 681 de 2025, 8 coinciden al peso y 1 más al sumar un traslado dentro de la misma entidad. Compromisos y giros cuadran en el total con el boletín de diciembre de 2025 de la SDH.
- **Limitaciones.** La base no trae rubro, proyecto, fuente de financiación ni mes, y no separa reservas de cuentas por pagar.

## Hallazgos

Desarrollados en `nota_tecnica.pdf`:

1. Se comprometió el 97,0 % del disponible y se giró el 87,7 %. Quedan $3,49 billones sin girar, el 96 % en inversión directa.
2. Cinco entidades concentran el 65 % de lo no girado; solo el IDU tiene el 31,8 %.
3. Entre el presupuesto inicial y los compromisos quedaron $2,18 billones sin ejecutar: $1,05 billones por reducción neta y $1,12 billones que caducaron sin comprometerse.
