"""
Ejecuta todo el flujo en orden:

    1. limpieza.py           Excel original → base limpia + validaciones + bitácora
    2. indicadores.py        base limpia → indicadores y cifras de los hallazgos
    3. conciliacion.py       base limpia → cruce con el Decreto 681 de 2025 y el boletín de la SDH
    4. construir_tablero.py  base limpia → docs/index.html
    5. nota_tecnica.py       indicadores → nota_tecnica.pdf (requiere reportlab y matplotlib)

Uso:  python src/ejecutar.py            (todo)
      python src/ejecutar.py --sin-pdf  (solo el tablero, sin la nota técnica)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import conciliacion  # noqa: E402
import construir_tablero  # noqa: E402
import indicadores  # noqa: E402
import limpieza  # noqa: E402

if __name__ == "__main__":
    limpieza.main()
    indicadores.main()
    conciliacion.main()
    construir_tablero.main()
    if "--sin-pdf" not in sys.argv:
        import nota_tecnica  # noqa: E402
        nota_tecnica.main()
