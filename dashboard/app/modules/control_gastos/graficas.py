"""Gráficas SVG en línea (sin librerías). Colores y texto vienen de clases CSS (.graf-*) que usan las variables de
app.css, así que siguen el tema claro/oscuro. Todo texto de usuario se escapa."""
from __future__ import annotations

from decimal import Decimal
from html import escape

from markupsafe import Markup

from . import calculo as c

BARRA_MAX = 24      # grosor máximo de barra
HUECO = 2           # separación entre barras que se tocan
RADIO = 4           # redondeo del extremo de datos


def _compacto(v: Decimal) -> str:
    v = float(v)
    if v >= 1_000_000:
        return f"₡{v / 1_000_000:g}M"
    if v >= 1_000:
        return f"₡{v / 1_000:g}K"
    return f"₡{v:g}"


def _completo(v: Decimal) -> str:
    return f"₡{v:,.2f}"


def _techo(maximo: Decimal) -> Decimal:
    """Máximo de eje redondo (1, 2, 2.5, 5 × 10^k) y ≥ al dato."""
    if maximo <= 0:
        return Decimal(1)
    pot = Decimal(10) ** (len(str(int(maximo))) - 1)
    for paso in (Decimal(1), Decimal("1.5"), Decimal(2), Decimal("2.5"), Decimal(5), Decimal(10)):
        if pot * paso >= maximo:
            return pot * paso
    return pot * 10


def _barra_vertical(x: float, base: float, alto: float, ancho: float, clase: str, titulo: str) -> str:
    """Columna con extremo superior redondeado y base recta, anclada a la línea base."""
    if alto <= 0:
        return ""
    r = min(RADIO, alto, ancho / 2)
    d = (f"M{x:.1f},{base:.1f} V{base - alto + r:.1f} Q{x:.1f},{base - alto:.1f} {x + r:.1f},{base - alto:.1f} "
         f"H{x + ancho - r:.1f} Q{x + ancho:.1f},{base - alto:.1f} {x + ancho:.1f},{base - alto + r:.1f} V{base:.1f} Z")
    return f'<path class="{clase}" d="{d}"><title>{escape(titulo)}</title></path>'


def barras_mensuales(filas: list[dict]) -> Markup:
    """Ingresos vs gastos por mes (columnas agrupadas)."""
    ancho, alto, izq, der, arr, aba = 720, 300, 64, 12, 12, 34
    area_w, area_h = ancho - izq - der, alto - arr - aba
    tope = _techo(max((max(f["ingresos"], f["gastos"]) for f in filas), default=Decimal(0)))
    base = arr + area_h
    banda = area_w / len(filas)
    barra = min(BARRA_MAX, (banda - 10 - HUECO) / 2)
    p = [f'<svg class="graf" viewBox="0 0 {ancho} {alto}" role="img" aria-label="Ingresos y gastos por mes, próximos '
         f'{len(filas)} meses. Los valores están en la tabla de proyección.">']
    for k in range(5):                              # rejilla recesiva + eje
        v = tope * k / 4
        y = base - area_h * k / 4
        p.append(f'<line class="graf-grid" x1="{izq}" x2="{ancho - der}" y1="{y:.1f}" y2="{y:.1f}"/>')
        p.append(f'<text class="graf-eje" x="{izq - 8}" y="{y + 4:.1f}" text-anchor="end">{escape(_compacto(v))}</text>')
    for i, f in enumerate(filas):
        x0 = izq + banda * i + (banda - (2 * barra + HUECO)) / 2
        for j, (clave, clase, nombre) in enumerate((("ingresos", "graf-ing", "Ingresos"), ("gastos", "graf-gas", "Gastos"))):
            h = float(f[clave] / tope) * area_h
            p.append(_barra_vertical(x0 + j * (barra + HUECO), base, h, barra, clase,
                                     f"{c.etiqueta(f['mes'])} · {nombre}: {_completo(f[clave])}"))
        p.append(f'<text class="graf-eje" x="{izq + banda * (i + 0.5):.1f}" y="{alto - 12}" text-anchor="middle">'
                 f'{escape(c.etiqueta(f["mes"]))}</text>')
    p.append("</svg>")
    return Markup("".join(p))


def barras_gastos(desglose: list[tuple[str, Decimal]]) -> Markup:
    """Gastos activos de un mes por concepto (barras horizontales, de mayor a menor)."""
    if not desglose:
        return Markup("")
    fila, izq, der, ancho = 30, 170, 96, 720
    alto = fila * len(desglose) + 8
    tope = max(v for _, v in desglose) or Decimal(1)
    area = ancho - izq - der
    p = [f'<svg class="graf" viewBox="0 0 {ancho} {alto}" role="img" aria-label="Gastos del mes por concepto, de mayor a menor.">']
    for i, (nombre, v) in enumerate(desglose):
        y = 4 + fila * i
        w = max(2.0, float(v / tope) * area)
        corto = nombre if len(nombre) <= 24 else nombre[:23] + "…"
        r = min(RADIO, w)
        d = (f"M{izq},{y + 3} H{izq + w - r:.1f} Q{izq + w:.1f},{y + 3} {izq + w:.1f},{y + 3 + r:.1f} "
             f"V{y + 3 + BARRA_MAX - r - 4:.1f} Q{izq + w:.1f},{y + BARRA_MAX - 1} {izq + w - r:.1f},{y + BARRA_MAX - 1} "
             f"H{izq} Z")
        p.append(f'<text class="graf-txt" x="{izq - 10}" y="{y + 19}" text-anchor="end">{escape(corto)}'
                 f'<title>{escape(nombre)}</title></text>')
        p.append(f'<path class="graf-gas" d="{d}"><title>{escape(nombre)}: {escape(_completo(v))}</title></path>')
        p.append(f'<text class="graf-txt" x="{izq + w + 8:.1f}" y="{y + 19}">{escape(_compacto(v))}</text>')
    p.append("</svg>")
    return Markup("".join(p))


def _eje(valor: Decimal) -> str:
    return ("−" + _compacto(-valor)) if valor < 0 else _compacto(valor)


def linea_acumulado(filas: list[dict]) -> Markup:
    """Saldo acumulado mes a mes (una sola serie: el título la nombra, sin leyenda). La línea cero va marcada."""
    print(filas)
    ancho, alto, izq, der, arr, aba = 720, 280, 64, 56, 16, 34
    area_w, area_h = ancho - izq - der, alto - arr - aba
    valores = [f["acumulado"] for f in filas]
    lo, hi = min(Decimal(0), *valores), max(Decimal(0), *valores)
    paso = _techo(max(hi - lo, Decimal(1)) / 4)
    lo, hi = (lo / paso).to_integral_value(rounding="ROUND_FLOOR") * paso, (hi / paso).to_integral_value(rounding="ROUND_CEILING") * paso
    if hi == lo:
        hi = lo + paso

    def y(v: Decimal) -> float:
        return arr + area_h * float((hi - v) / (hi - lo))

    banda = area_w / len(filas)
    xs = [izq + banda * (i + 0.5) for i in range(len(filas))]
    p = [f'<svg class="graf" viewBox="0 0 {ancho} {alto}" role="img" aria-label="Saldo acumulado proyectado a '
         f'{len(filas)} meses. Los valores están en la tabla de proyección.">']
    t = lo
    while t <= hi:
        clase = "graf-cero" if t == 0 else "graf-grid"
        p.append(f'<line class="{clase}" x1="{izq}" x2="{ancho - der}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        p.append(f'<text class="graf-eje" x="{izq - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{escape(_eje(t))}</text>')
        t += paso
    puntos = " ".join(f"{x:.1f},{y(v):.1f}" for x, v in zip(xs, valores))
    p.append(f'<polyline class="graf-linea" points="{puntos}"/>')
    for x, f in zip(xs, filas):
        tip = escape(f"{c.etiqueta(f['mes'])} · Saldo acumulado: {_completo(f['acumulado'])}")
        p.append(f'<circle class="graf-punto" cx="{x:.1f}" cy="{y(f["acumulado"]):.1f}" r="4"/>')
        p.append(f'<circle class="graf-hit" cx="{x:.1f}" cy="{y(f["acumulado"]):.1f}" r="12"><title>{tip}</title></circle>')
        p.append(f'<text class="graf-eje" x="{x:.1f}" y="{alto - 12}" text-anchor="middle">{escape(c.etiqueta(f["mes"]))}</text>')
    ultimo = filas[-1]["acumulado"]    # etiqueta solo el valor final, el resto va en el tooltip y la tabla
    p.append(f'<text class="graf-txt" x="{xs[-1] + 10:.1f}" y="{y(ultimo) + 4:.1f}">{escape(_eje(ultimo))}</text>')
    p.append("</svg>")
    return Markup("".join(p))

