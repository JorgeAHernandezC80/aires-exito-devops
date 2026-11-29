"""Genera el sitio estático del reporte (lo publica el pipeline de CD en Render).

    python -m aires_exito reporte --entrada data/aires_acondicionados_exito.csv --salida _site

Solo usa la librería estándar y pandas: los gráficos son SVG escritos a mano.
"""

from __future__ import annotations

import html
import json
import shutil
from datetime import date
from pathlib import Path

import pandas as pd

from . import BASE_URL, __version__
from .analisis import indicadores, resumen_precios

# --------------------------------------------------------------------------- formato


def cop(valor: float) -> str:
    """1234567.8 -> '$1.234.568' (separador de miles colombiano)."""
    return "$" + f"{round(valor):,}".replace(",", ".")


def pct(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",") + " %"


def _e(texto) -> str:
    return html.escape(str(texto), quote=True)


# --------------------------------------------------------------------------- gráficos


def barras_horizontales(filas: list[tuple[str, float, str]], titulo: str, ancho: int = 640) -> str:
    """SVG de barras horizontales de una sola serie.

    filas: (etiqueta, valor, texto mostrado en la punta y en el tooltip).
    """
    if not filas:
        return ""
    alto_fila, grosor, margen_izq = 34, 20, 170
    # espacio para el texto de la punta: ~7.5 px por carácter a 13 px (antes era fijo y se cortaba)
    margen_der = 16 + int(7.5 * max(len(t) for _, _, t in filas))
    alto = alto_fila * len(filas) + 8
    maximo = max(v for _, v, _ in filas) or 1
    util = ancho - margen_izq - margen_der
    partes = [
        f'<svg class="grafico" viewBox="0 0 {ancho} {alto}" role="img" '
        f'aria-label="{_e(titulo)}" width="100%">',
        f'<line class="base" x1="{margen_izq}" y1="0" x2="{margen_izq}" y2="{alto}"/>',
    ]
    for i, (etiqueta, valor, texto) in enumerate(filas):
        y = i * alto_fila + (alto_fila - grosor) / 2 + 4
        w = max(util * valor / maximo, 2)
        r = min(4, w)
        # barra con punta redondeada (4px) y base recta en el eje
        d = (
            f"M{margen_izq},{y} h{w - r} a{r},{r} 0 0 1 {r},{r} v{grosor - 2 * r} "
            f"a{r},{r} 0 0 1 {-r},{r} h{-(w - r)} z"
        )
        cy = y + grosor / 2
        partes.append(
            f'<g class="barra" tabindex="0" data-tip="{_e(etiqueta)}: {_e(texto)}">'
            f'<rect class="hit" x="0" y="{y - 6}" width="{ancho}" height="{grosor + 12}"/>'
            f'<path class="marca" d="{d}"/>'
            f'<text class="etq" x="{margen_izq - 10}" y="{cy}" text-anchor="end">'
            f"{_e(etiqueta)}</text>"
            f'<text class="val" x="{margen_izq + w + 8}" y="{cy}">{_e(texto)}</text>'
            f"<title>{_e(etiqueta)}: {_e(texto)}</title></g>"
        )
    partes.append("</svg>")
    return "".join(partes)


# --------------------------------------------------------------------------- datos


def calcular(df: pd.DataFrame) -> dict:
    aires = df[df["es_aire"]] if "es_aire" in df else df
    tipo = (
        aires[aires["tipo"].isin(["Inverter", "Convencional"])]
        .groupby("tipo")["precio_actual"]
        .agg(["count", "median"])
    )
    por_btu = (
        aires.dropna(subset=["btu"])
        .groupby("btu")["precio_actual"]
        .agg(["count", "median"])
        .query("count >= 2")
    )
    marcas = aires["marca"].value_counts().head(8)
    return {
        "total": len(df),
        "aires": len(aires),
        "precios_aires": resumen_precios(aires) if len(aires) else None,
        "indicadores": indicadores(df),
        "categorias": df["categoria"].value_counts().to_dict() if "categoria" in df else {},
        "tipo": {
            k: {"n": int(v["count"]), "mediana": float(v["median"])} for k, v in tipo.iterrows()
        },
        "btu": {
            int(k): {"n": int(v["count"]), "mediana": float(v["median"])}
            for k, v in por_btu.iterrows()
        },
        "marcas": {k: int(v) for k, v in marcas.items()},
    }


# --------------------------------------------------------------------------- página

CSS = """
.viz-root{
 color-scheme:light;--page:#f2f6fb;--surface:#fff;--surface-alt:#f7f9fc;
 --ink:#15263d;--secondary:#56677d;--muted:#75849a;--border:#e2e9f1;
 --blue:#3985ef;--teal:#13a88a;--orange:#f5a441;--purple:#8e6de8;
 font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
 background:radial-gradient(ellipse at 12% 0%,#e0efff 0,transparent 34rem),var(--page);
 color:var(--ink);margin:0;min-height:100vh}
@media (prefers-color-scheme:dark){.viz-root{
 color-scheme:dark;--page:#0d1726;--surface:#142235;--surface-alt:#192b42;
 --ink:#edf4fc;--secondary:#bdcbe0;--muted:#92a5bd;--border:#2a3d55;
 --blue:#69a8ff;--teal:#46d3b1;--orange:#ffc06d;--purple:#b19aff;
 background:radial-gradient(ellipse at 12% 0%,#193956 0,transparent 34rem),var(--page)}}
*{box-sizing:border-box}
main{max-width:1120px;margin:0 auto;padding:36px 24px 72px}
.hero{position:relative;display:flex;align-items:flex-end;justify-content:space-between;gap:24px;
 overflow:hidden;isolation:isolate;min-height:250px;padding:36px 40px;border-radius:26px;
 background:linear-gradient(120deg,#102847 0%,#16446b 58%,#127c83 120%);
 box-shadow:0 22px 50px #173a5c26;color:#fff}
.hero:after{position:absolute;z-index:-1;content:"";width:340px;height:340px;right:9%;
 top:-210px;border:1px solid #ffffff25;border-radius:50%;
 box-shadow:0 0 0 38px #ffffff08,0 0 0 78px #ffffff08,0 0 0 120px #ffffff06}
.hero-copy{max-width:720px}
.eyebrow{display:inline-flex;align-items:center;gap:9px;margin:0 0 18px;color:#b8e4ff;
 font-size:.75rem;font-weight:750;letter-spacing:.13em;text-transform:uppercase}
.eyebrow:before{content:"";width:8px;height:8px;border-radius:50%;background:#56e0bd;
 box-shadow:0 0 14px #56e0bd}
h1{max-width:680px;margin:0;font-size:clamp(2rem,4vw,3.35rem);line-height:1.06;
 letter-spacing:-.045em}
.hero-meta{margin:16px 0 0;color:#d0dfed;font-size:.95rem;line-height:1.7}
.hero-meta a{color:#fff;text-decoration-color:#8bd5ff;text-underline-offset:4px}
.hero-link{position:relative;z-index:1;flex:none;padding:11px 15px;border:1px solid #ffffff55;
 border-radius:999px;color:#fff;text-decoration:none;font-size:.85rem;font-weight:700;
 transition:background .2s,border-color .2s}
.hero-link:hover{background:#ffffff18;border-color:#ffffffaa}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:20px 0 34px}
.tile{position:relative;overflow:hidden;min-height:142px;padding:20px 21px;
 border:1px solid var(--border);border-radius:18px;background:var(--surface);
 box-shadow:0 7px 22px #19344f0a}
.tile:before{position:absolute;top:0;left:20px;width:42px;height:3px;border-radius:0 0 4px 4px;
 background:var(--metric-color,var(--blue));content:""}
.tile:nth-child(2){--metric-color:var(--teal)}
.tile:nth-child(3){--metric-color:var(--orange)}
.tile:nth-child(4){--metric-color:var(--purple)}
.tile .n{margin:10px 0 7px;font-size:clamp(1.45rem,2.4vw,2rem);font-weight:760;
 letter-spacing:-.04em;font-variant-numeric:tabular-nums;line-height:1.1}
.tile .l{color:var(--secondary);font-size:.84rem;line-height:1.45}
.panel{margin:14px 0;padding:24px 26px;border:1px solid var(--border);
 border-radius:20px;background:var(--surface);box-shadow:0 7px 22px #19344f0a}
.section-heading{display:flex;align-items:flex-start;gap:14px;margin-bottom:16px}
.section-number{display:grid;place-items:center;flex:none;width:34px;height:34px;
 border-radius:11px;background:var(--surface-alt);color:var(--blue);
 font-size:.75rem;font-weight:800}
h2{margin:0;font-size:1.08rem;letter-spacing:-.02em}
.section-heading .nota{margin:5px 0 0}
.nota{color:var(--muted);font-size:.84rem;line-height:1.55}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;
 clip:rect(0,0,0,0);white-space:nowrap;border:0}
.grafico{display:block;width:100%;height:auto;overflow:visible}
.grafico text{font-size:13px;dominant-baseline:middle;fill:var(--secondary)}
.grafico .val{fill:var(--ink);font-variant-numeric:tabular-nums}
.grafico .marca{fill:var(--blue)}.grafico .base{stroke:var(--border);stroke-width:1}
.grafico .hit{fill:transparent}.barra:hover .marca,.barra:focus .marca{opacity:.78}
.barra:focus{outline:none}.barra:focus .etq{text-decoration:underline}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--surface);
 padding:7px 10px;border:1px solid var(--border);border-radius:9px;
 box-shadow:0 8px 24px #0003;font-size:13px;display:none;z-index:9}
.table-toolbar{display:flex;align-items:center;justify-content:space-between;gap:14px;
 flex-wrap:wrap;margin:2px 0 14px}
.search-box{display:flex;align-items:center;gap:10px;flex:1;min-width:min(100%,270px);
 max-width:440px;padding:0 13px;border:1px solid var(--border);border-radius:11px;
 background:var(--surface-alt);color:var(--muted)}
.search-box svg{flex:none;width:17px;height:17px}
input{width:100%;padding:11px 0;border:0;outline:0;background:transparent;
 color:var(--ink);font:inherit;font-size:.88rem}
input::placeholder{color:var(--muted)}
#conteo{white-space:nowrap}
.tabla-scroll{overflow-x:auto;border:1px solid var(--border);border-radius:13px}
table{border-collapse:collapse;width:100%;min-width:760px;font-size:.84rem}
th,td{text-align:left;padding:11px 12px;border-bottom:1px solid var(--border)}
th{position:sticky;top:0;background:var(--surface-alt);color:var(--secondary);
 font-size:.72rem;font-weight:750;letter-spacing:.06em;text-transform:uppercase;cursor:pointer}
tbody tr{transition:background .15s}
tbody tr:hover{background:var(--surface-alt)}
tbody tr:last-child td{border-bottom:0}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td:nth-child(5){font-weight:700;font-variant-numeric:tabular-nums}
a{color:var(--blue)}
.report-links{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}
.report-links a{padding:8px 12px;border:1px solid var(--border);border-radius:999px;
 color:var(--secondary);font-size:.8rem;font-weight:650;text-decoration:none}
.report-links a:hover{border-color:var(--blue);color:var(--blue)}
footer{margin-top:30px;padding:0 4px;color:var(--muted);font-size:.8rem;line-height:1.7}
@media(max-width:760px){
 main{padding:18px 14px 48px}
 .hero{align-items:flex-start;flex-direction:column;min-height:0;padding:28px 24px;
  border-radius:20px}
 .hero-link{margin-top:2px}
 .tiles{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:14px 0 22px}
 .tile{min-height:126px;padding:16px}
 .panel{padding:19px 16px;border-radius:16px}
 .section-heading{gap:10px}
}
@media(max-width:420px){
 .tile .n{font-size:1.35rem}
 .hero-meta{font-size:.85rem}
}
"""

JS = """
const tip=document.getElementById('tip');
document.querySelectorAll('.barra').forEach(b=>{
 const show=e=>{tip.textContent=b.dataset.tip;tip.style.display='block';
  const r=b.getBoundingClientRect();const x=e.clientX??r.left+r.width/2,y=e.clientY??r.top;
  tip.style.left=Math.min(x+12,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(y-36)+'px'};
 b.addEventListener('mousemove',show);b.addEventListener('focus',show);
 ['mouseleave','blur'].forEach(ev=>b.addEventListener(ev,()=>tip.style.display='none'));});
const q=document.getElementById('buscar'),filas=[...document.querySelectorAll('#tabla tbody tr')];
q.addEventListener('input',()=>{const t=q.value.toLowerCase();let n=0;
 filas.forEach(f=>{const ok=f.textContent.toLowerCase().includes(t);f.hidden=!ok;n+=ok});
 document.getElementById('conteo').textContent=n+' productos';});
document.querySelectorAll('#tabla th').forEach((th,i)=>th.addEventListener('click',()=>{
 const asc=th.dataset.asc!=='1';th.dataset.asc=asc?'1':'0';const tb=th.closest('table').tBodies[0];
 const k=f=>{const c=f.cells[i];return c.dataset.v!==undefined?+c.dataset.v:c.textContent};
 [...tb.rows].sort((a,b)=>(k(a)>k(b)?1:-1)*(asc?1:-1)).forEach(r=>tb.appendChild(r));}));
"""


def construir_html(df: pd.DataFrame, r: dict, fecha: str) -> str:
    p = r["precios_aires"]
    ind = r["indicadores"]
    tiles = [
        (str(r["total"]), "productos en el listado de la categoría"),
        (str(r["aires"]), "son equipos de aire acondicionado"),
        (cop(p["mediana"]) if p else "–", "precio mediano de un equipo"),
        (pct(ind["pct_con_descuento"]), "publican precio anterior (oferta)"),
    ]
    g_cat = barras_horizontales(
        [(k, v, f"{v} productos") for k, v in r["categorias"].items()],
        "Productos por categoría real",
    )
    g_btu = barras_horizontales(
        [(f"{k:,} BTU".replace(",", "."), v["mediana"], f"{cop(v['mediana'])} (n={v['n']})")
         for k, v in sorted(r["btu"].items())],
        "Precio mediano por capacidad",
    )  # fmt: skip
    g_tipo = barras_horizontales(
        [(k, v["mediana"], f"{cop(v['mediana'])} (n={v['n']})") for k, v in r["tipo"].items()],
        "Precio mediano por tecnología",
    )
    g_marca = barras_horizontales(
        [(k, v, f"{v} equipos") for k, v in r["marcas"].items()], "Marcas con más equipos"
    )

    aires = df[df["es_aire"]] if "es_aire" in df else df
    filas = []
    for _, f in aires.sort_values("precio_actual").iterrows():
        btu = "" if pd.isna(f["btu"]) else f"{int(f['btu']):,}".replace(",", ".")
        desc = "" if pd.isna(f["descuento_calc"]) else pct(f["descuento_calc"])
        filas.append(
            f'<tr><td><a href="{_e(f["url"])}" rel="noopener">{_e(f["nombre"])}</a></td>'
            f"<td>{_e(f['marca'])}</td><td>{_e(f['tipo'])}</td>"
            f'<td class="num" data-v="{0 if not btu else int(f["btu"])}">{btu}</td>'
            f'<td class="num" data-v="{f["precio_actual"]}">{cop(f["precio_actual"])}</td>'
            f'<td class="num" data-v="{f["descuento_calc"] if desc else 0}">{desc}</td>'
            f"<td>{_e(f['vendedor'])}</td></tr>"
        )

    tiles_html = "".join(
        f'<article class="tile"><div class="n">{_e(n)}</div>'
        f'<div class="l">{_e(lab)}</div></article>'
        for n, lab in tiles
    )
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aires acondicionados en Éxito.com – reporte</title>
<style>{CSS}</style></head>
<body class="viz-root"><main>
<header class="hero">
 <div class="hero-copy">
  <p class="eyebrow">Reporte de mercado · Éxito.com</p>
  <h1>Aires acondicionados</h1>
  <p class="hero-meta">Extracción del {_e(fecha)} · {ind["paginas"]} páginas del listado<br>
  <a href="{BASE_URL}">Ver categoría en Éxito.com ↗</a></p>
 </div>
 <a class="hero-link" href="#tabla">Explorar equipos ↓</a>
</header>
<section class="tiles" aria-label="Indicadores principales">{tiles_html}</section>

<section class="panel">
 <div class="section-heading"><span class="section-number">01</span><div>
  <h2>¿Qué hay realmente en la categoría?</h2>
  <p class="nota">El listado también mezcla ventiladores, enfriadores, calentadores y repuestos.</p>
 </div></div>
 {g_cat}
</section>

<section class="panel">
 <div class="section-heading"><span class="section-number">02</span><div>
  <h2>Precio mediano según capacidad</h2>
  <p class="nota">Solo capacidades con al menos 2 equipos; la mediana reduce el efecto de precios
  extremos.</p>
 </div></div>
 {g_btu}
</section>

<section class="panel">
 <div class="section-heading"><span class="section-number">03</span><div>
  <h2>Inverter frente a convencional</h2>
  <p class="nota">Compara el precio mediano por tecnología.</p>
 </div></div>
 {g_tipo}
</section>

<section class="panel">
 <div class="section-heading"><span class="section-number">04</span><div>
  <h2>Marcas con más equipos publicados</h2>
  <p class="nota">Las marcas con mayor presencia entre los equipos identificados.</p>
 </div></div>
 {g_marca}
</section>

<section class="panel">
 <div class="section-heading"><span class="section-number">05</span><div>
  <h2>Explora los equipos</h2>
  <p class="nota">Filtra por nombre, marca o vendedor; haz clic en un encabezado para ordenar.</p>
 </div></div>
 <div class="table-toolbar">
  <label class="search-box"><span class="sr-only">Buscar equipo</span>
   <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
    stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/>
    <path d="m20 20-4-4"/></svg>
   <input id="buscar" type="search" placeholder="Filtrar por nombre, marca o vendedor…"
    aria-label="Filtrar tabla">
  </label>
  <span id="conteo" class="nota">{len(filas)} productos</span>
 </div>
 <div class="tabla-scroll"><table id="tabla"><thead><tr><th>Producto</th><th>Marca</th><th>Tipo</th>
 <th class="num">BTU</th><th class="num">Precio</th><th class="num">Desc.</th><th>Vendedor</th>
 </tr></thead><tbody>{"".join(filas)}</tbody></table></div>
 <nav class="report-links" aria-label="Descargas del reporte">
  <a href="datos.csv">Descargar CSV completo</a><a href="resumen.json">Ver resumen JSON</a>
 </nav>
</section>

<footer>Reporte de aires-exito v{__version__}.
Proyecto académico – IU Digital de Antioquia, Programación para Análisis de Datos.
Datos públicos del sitio, sin información personal.</footer>
</main><div id="tip" role="tooltip"></div><script>{JS}</script></body></html>
"""


def generar_sitio(entrada: Path, salida: Path, fecha: str | None = None) -> dict:
    df = pd.read_csv(entrada, encoding="utf-8-sig")
    r = calcular(df)
    fecha = fecha or date.today().isoformat()
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "index.html").write_text(construir_html(df, r, fecha), encoding="utf-8")
    shutil.copyfile(entrada, salida / "datos.csv")
    (salida / "resumen.json").write_text(
        json.dumps({"fecha": fecha, **r}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (salida / ".nojekyll").write_text("", encoding="utf-8")
    return r
