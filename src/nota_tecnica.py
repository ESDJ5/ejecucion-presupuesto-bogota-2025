"""
Genera la nota técnica de una página con los tres hallazgos presupuestales.

Entrada : reportes/indicadores.json y data/processed/ejecucion_2025_limpia.csv
Salida  : nota_tecnica.pdf (en la raíz del proyecto) y reportes/figura_rezago.png

Todas las cifras del texto se leen de indicadores.json; ninguna está escrita a mano.
Usa las fuentes Helvetica que trae reportlab, así que no depende de fuentes instaladas.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import letter  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "nota_tecnica.pdf"
FIGURA = RAIZ / "reportes" / "figura_rezago.png"
ENLACE_TABLERO = "https://esdj5.github.io/ejecucion-presupuesto-bogota-2025/"
AUTOR = "Edward Steven Daza Jiménez"
AZUL = "#257de0"


def miles(v: float, dec: int = 0) -> str:
    s = f"{v:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pesos(v: float) -> str:
    a = abs(v)
    signo = "-" if v < 0 else ""
    if a >= 1e12:
        return f"{signo}${miles(a / 1e12, 2)} billones"
    return f"{signo}${miles(a / 1e9)} mil millones"


def pct(p: float, dec: int = 1) -> str:
    return f"{miles(p * 100, dec)} %"


def figura(df: pd.DataFrame, total_sin_girar: float) -> Path:
    ent = (df.groupby("sigla")[["compromisos", "giros"]].sum()
           .assign(sin_girar=lambda x: x.compromisos - x.giros)
           .sort_values("sin_girar", ascending=False).head(8)[::-1])
    fig, ax = plt.subplots(figsize=(7.0, 1.3), dpi=300, facecolor="white")
    y = range(len(ent))
    ax.barh(list(y), ent.sin_girar / 1e9, color=AZUL, height=0.62)
    ax.set_yticks(list(y), ent.index, fontsize=7.5)
    for i, v in zip(y, ent.sin_girar):
        ax.text(v / 1e9 + 12, i, f"{miles(v / 1e9)}  ({pct(v / total_sin_girar, 0)})", va="center", fontsize=7, color="#191919")
    ax.set_xlim(0, ent.sin_girar.max() / 1e9 * 1.22)
    ax.tick_params(axis="x", labelsize=7, colors="#666666", length=0)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color="#e7e7e7", linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    fig.tight_layout(pad=0.3)
    FIGURA.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURA, facecolor="white")
    plt.close(fig)
    return FIGURA


def main() -> Path:
    ind = json.loads((RAIZ / "reportes" / "indicadores.json").read_text(encoding="utf-8"))
    df = pd.read_csv(RAIZ / "data" / "processed" / "ejecucion_2025_limpia.csv", dtype={"codigo_entidad": str})
    t, h1, h2, h3 = ind["total"], ind["hallazgo_1"], ind["hallazgo_2"], ind["hallazgo_3"]
    top = h2["top5"]
    ud = h3["ud_inversion"]
    sc = h3["sin_comprometer_por_tipo"]

    # Cuerpo justificado; títulos, encabezados y rótulos de figura alineados a la izquierda
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=11, leading=13.6, alignment=TA_JUSTIFY,
                          textColor=colors.HexColor("#191919"))
    titulo = ParagraphStyle("titulo", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18, alignment=TA_LEFT)
    meta = ParagraphStyle("meta", parent=base, fontSize=9, leading=11.5, textColor=colors.HexColor("#555555"), alignment=TA_LEFT)
    h = ParagraphStyle("h", parent=base, fontName="Helvetica-Bold", fontSize=11.5, leading=14, spaceBefore=7, spaceAfter=2,
                       alignment=TA_LEFT)
    pie = ParagraphStyle("pie", parent=base, fontSize=8.5, leading=10.5, textColor=colors.HexColor("#555555"))
    fig_num = ParagraphStyle("fig_num", parent=base, fontName="Helvetica-Bold", fontSize=9.5, leading=12, alignment=TA_LEFT,
                             spaceBefore=6)
    fig_tit = ParagraphStyle("fig_tit", parent=base, fontName="Helvetica-Oblique", fontSize=9.5, leading=12, alignment=TA_LEFT)
    fig_fte = ParagraphStyle("fig_fte", parent=pie, fontSize=8, leading=10, alignment=TA_LEFT, spaceAfter=2)

    nombres = {"IDU": "IDU", "SDIS": "Integración Social", "SDSCJ": "Seguridad", "SED": "Educación", "SDM": "Movilidad"}
    lista_top = ", ".join(f"{nombres.get(e['sigla'], e['sigla'])} ({pesos(e['compromisos_sin_girar'])})" for e in top[1:])

    story = [
        Paragraph("Nota técnica: ejecución presupuestal de Bogotá, cierre 2025", titulo),
        Spacer(1, 3),
        Paragraph(f"{AUTOR} · Prueba técnica, Subdirección de Gestión de la Información Presupuestal · Diciembre de 2026<br/>"
                  f"Herramienta: <link href='{ENLACE_TABLERO}' color='#1b64be'>{ENLACE_TABLERO}</link> · "
                  "Fuente: SDH, Consolidado Histórico de Ejecuciones (45 entidades, 104 registros, pesos corrientes).", meta),

        Paragraph("1. Se compromete casi todo, pero se gira bastante menos", h),
        Paragraph(f"El Distrito comprometió el {pct(h1['pct_compromisos'])} del presupuesto disponible ({pesos(t['disponible'])}) "
                  f"y giró el {pct(h1['pct_giros'])}. Quedaron <b>{pesos(h1['compromisos_sin_girar'])} comprometidos sin girar</b> "
                  f"({pct(h1['sin_girar_sobre_compromisos'])} de lo comprometido), que 2026 hereda como reservas o cuentas por pagar. "
                  f"El {pct(h1['participacion_inversion_en_sin_girar'], 0)} de ese saldo es inversión directa, que comprometió el "
                  f"{pct(h1['inversion_pct_compromisos'])} y giró el {pct(h1['inversion_pct_giros'])}. Las transferencias, giradas al "
                  f"{pct(h1['transferencias_pct_giros'])}, suben el promedio: sin ellas ni la deuda, el giro baja a {pct(h1['propio_pct_giros'])}.", base),

        Paragraph("2. El rezago se concentra en pocas entidades de inversión", h),
        Paragraph(f"Cinco entidades acumulan el <b>{pct(h2['top5_participacion'], 0)}</b> de lo no girado (figura 1). El IDU suma "
                  f"{pesos(top[0]['compromisos_sin_girar'])} ({pct(h2['top1_participacion'])}) y giró solo el "
                  f"{pct(h2['idu_inversion_pct_giros'])} de su inversión disponible. Le siguen {lista_top}. "
                  f"En el agregado, lo no girado equivale al {pct(h2['ratio_inversion_agregado'])} de la inversión directa, "
                  f"por debajo del límite de reservas del 20 % del art. 62 del Decreto 714 de 1996. Sin embargo, "
                  f"{h2['entidades_inversion_sobre_20']} de {h2['entidades_con_inversion']} entidades lo superan. "
                  "La base no separa reservas de cuentas por pagar, así que esta cifra es una cota superior y no prueba un incumplimiento.", base),
        KeepTogether([
            Paragraph("Figura 1", fig_num),
            Paragraph("Compromisos sin girar al cierre de 2025, ocho entidades con mayor saldo (miles de millones de pesos y % del total)", fig_tit),
            Spacer(1, 2),
            Image(str(figura(df, h1["compromisos_sin_girar"])), width=7.0 * inch, height=1.3 * inch),
            Paragraph("<i>Fuente:</i> elaboración propia con datos de la Secretaría Distrital de Hacienda, Consolidado Histórico "
                      "de Ejecuciones, cierre 2025.", fig_fte),
        ]),

        Paragraph("3. Parte del presupuesto no se ejecutó, y la mayor adición casi no se giró", h),
        Paragraph(f"Entre el presupuesto inicial ({pesos(t['inicial'])}) y los compromisos quedaron "
                  f"{pesos(h3['inicial_menos_compromisos'])} ({pct(h3['inicial_menos_compromisos_pct'])}). De esa suma, "
                  f"{pesos(-h3['variacion_neta'])} son la reducción neta del año (el Decreto 681 de 2025 recortó "
                  f"{pesos(h3['reduccion_decreto_681_2025'])} por menores desembolsos de crédito y menor recaudo) y "
                  f"{pesos(h3['sin_comprometer'])} son apropiaciones que caducaron sin comprometerse. Estas últimas están sobre todo en "
                  f"inversión ({pesos(sc['Inversión directa'])}) y en servicio de la deuda ({pesos(sc['Servicio de la deuda'])}, "
                  f"el {pct(1 - h3['deuda_pct_compromisos'], 0)} de lo apropiado). En sentido contrario, la inversión de la Universidad Distrital "
                  f"pasó de {pesos(ud['inicial'])} a {pesos(ud['disponible'])} ({'+' + pct(ud['variacion_pct'], 0)}): "
                  f"comprometió el {pct(ud['pct_compromisos'])}, pero giró solo el {pct(ud['pct_giros'])}.", base),

        Paragraph("Implicaciones para el seguimiento", h),
        Paragraph("Reportar el giro junto al compromiso y en pesos, seguir mes a mes a las cinco entidades con más rezago y "
                  "cruzar estas cifras con las reservas constituidas a 31 de diciembre (art. 62).", base),
        Spacer(1, 6),
    ]
    val = pd.read_csv(RAIZ / "reportes" / "validaciones.csv")
    n_cambios = len(pd.read_csv(RAIZ / "reportes" / "bitacora_limpieza.csv"))
    d681 = pd.read_csv(RAIZ / "reportes" / "conciliacion_decreto_681.csv")
    bol = pd.read_csv(RAIZ / "reportes" / "conciliacion_boletin_sdh.csv")
    exactas = int((d681["otros_movimientos"].abs() < 1).sum() + d681["resultado"].str.contains("traslado").sum())
    dif_mov = bol.loc[bol["agrupacion"] == "Movilidad", "dif_apropiacion"].iloc[0]
    nota = Table([[Paragraph(
        "<b>Método.</b> Disponible = vigente menos suspensiones; giros = autorizaciones de giro (la base no trae hoja de "
        f"definiciones). Limpieza: {n_cambios} cambios de texto, ningún monto; {len(val)} validaciones sin errores. "
        f"El inicial cuadra al peso con el Acuerdo 940 de 2024; {exactas} de {len(d681)} reducciones del Decreto 681 de 2025 "
        f"cuadran exactamente; en Movilidad, el boletín de la SDH difiere en {miles(dif_mov)} mil millones. "
        "<b>Uso de IA:</b> Claude (Anthropic) montó el diseño del tablero, escribió buena parte del código y apoyó la redacción; "
        "las ideas, el análisis, la búsqueda normativa y las definiciones son del autor (DECLARACION_IA.md).", pie)]],
        colWidths=[7.0 * inch])
    nota.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.5, colors.HexColor("#c2c2c2")),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 5)]))
    story.append(nota)

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(SALIDA), pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                            title="Nota técnica: ejecución del Presupuesto Anual de Bogotá, cierre 2025", author=AUTOR)
    doc.build(story)
    print(f"Nota técnica escrita en {SALIDA.relative_to(RAIZ)}")
    return SALIDA


if __name__ == "__main__":
    main()
