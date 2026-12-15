"""MALQ · panel de ventas sobre SQLite (Streamlit).

Consulta la base de datos de prueba (data/test.db) y representa los resultados:
KPIs, evolución mensual, productos más vendidos, reparto por categoría y ventas
por tienda, cada uno con su gráfica (Altair) y su tabla de datos.

Las tres primeras secciones son las gráficas que pide el enunciado, cada una con
la consulta SQL de la que sale: pedidos con y sin fecha, unidades por producto y
día del último mes con datos, y reparto por categoría de todo el histórico.

Arranque:  uv run streamlit run app.py
"""

import calendar
import sqlite3
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

AUTOR = "Manuel Landeira"
DB = Path(__file__).parent / "data" / "test.db"
COLOR = "#0e6f68"

st.set_page_config(page_title=f"Panel de ventas · {AUTOR}", layout="wide")
st.title(f"Panel de ventas · {AUTOR}")
st.caption(
    "Práctica de Streamlit · datos de `data/test.db` "
    "(tablas sales_uuid, products_uuid y stores_uuid)"
)


# --- acceso a datos ---------------------------------------------------------


@st.cache_data(show_spinner=False)
def consultar(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Ejecuta una consulta de solo lectura y devuelve un DataFrame."""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(sql, con, params=list(params))
    finally:
        con.close()


# Vista común: ventas con el nombre de producto y de tienda ya resueltos.
VISTA = """
WITH v AS (
    SELECT s.transaction_id, s.quantity, s.price, s.transaction_date,
           COALESCE(p.product_name, '(sin producto)')  AS producto,
           COALESCE(p.category, '(sin categoría)')     AS categoria,
           COALESCE(t.store_name, '(sin tienda)')      AS tienda,
           COALESCE(t.location, '—')                   AS ciudad
    FROM sales_uuid s
    LEFT JOIN products_uuid p ON p.product_id = s.product_id
    LEFT JOIN stores_uuid  t ON t.store_id   = s.store_id
)
"""

SQL_KPIS = (
    VISTA
    + """
SELECT COUNT(*)                                   AS transacciones,
       COALESCE(SUM(quantity), 0)                 AS unidades,
       COALESCE(SUM(quantity * price), 0)         AS ingresos,
       COALESCE(AVG(quantity * price), 0)         AS ticket
FROM v {filtro}
"""
)
SQL_MENSUAL = (
    VISTA
    + """
SELECT substr(transaction_date, 1, 7) AS mes,
       COUNT(*)                        AS transacciones,
       SUM(quantity * price)           AS ingresos
FROM v
WHERE {cond} AND transaction_date IS NOT NULL AND trim(transaction_date) <> ''
GROUP BY mes
ORDER BY mes
"""
)
SQL_PRODUCTOS = (
    VISTA
    + """
SELECT producto, categoria,
       SUM(quantity) AS unidades, SUM(quantity * price) AS ingresos
FROM v {filtro}
GROUP BY producto, categoria
ORDER BY ingresos DESC, producto
LIMIT 10
"""
)
SQL_CATEGORIAS = (
    VISTA
    + """
SELECT categoria, COUNT(*) AS ventas, SUM(quantity * price) AS ingresos
FROM v {filtro}
GROUP BY categoria
ORDER BY ingresos DESC
"""
)

# --- consultas de la tarea del 6/11/2025 (clase) ----------------------------

# Tarea nº 7: total de ventas por tienda
SQL_TIENDAS = (
    VISTA
    + """
SELECT tienda, ciudad, COUNT(*) AS ventas,
       SUM(quantity) AS unidades, SUM(quantity * price) AS ingresos
FROM v {filtro}
GROUP BY tienda, ciudad
ORDER BY ingresos DESC
"""
)

# Tarea nº 8: productos con más de N unidades vendidas (HAVING)
SQL_MIN_UNIDADES = (
    VISTA
    + """
SELECT producto, SUM(quantity) AS unidades
FROM v {filtro}
GROUP BY producto
HAVING SUM(quantity) > ?
ORDER BY unidades DESC
"""
)

# Tarea nº 2: productos de una categoría, ordenados alfabéticamente
SQL_CATALOGO = """
SELECT product_id, product_name, category
FROM products_uuid
WHERE category = ?
ORDER BY product_name
"""

if not DB.exists():
    st.error(f"No encuentro la base de datos en {DB}. Añádela a la carpeta data/.")
    st.stop()


# --- filtros ----------------------------------------------------------------


@st.cache_data(show_spinner=False)
def opciones() -> tuple[list[str], list[str], dict]:
    """Categorías, tiendas y aviso de filas sin correspondencia."""
    cat = consultar(
        "SELECT DISTINCT p.category FROM products_uuid p ORDER BY 1"
    )["category"].tolist()
    tie = consultar("SELECT DISTINCT store_name FROM stores_uuid ORDER BY 1")[
        "store_name"
    ].tolist()
    huerf = consultar(
        """
        SELECT
          (SELECT COUNT(*) FROM sales_uuid s
             LEFT JOIN products_uuid p ON p.product_id = s.product_id
            WHERE p.product_id IS NULL) AS productos,
          (SELECT COUNT(*) FROM sales_uuid s
             LEFT JOIN stores_uuid t ON t.store_id = s.store_id
            WHERE t.store_id IS NULL) AS tiendas
        """
    ).iloc[0]
    return cat, tie, huerf.to_dict()


categorias, tiendas, huerfanos = opciones()

with st.sidebar:
    st.subheader("Filtros")
    sel_cat = st.multiselect("Categoría", categorias, placeholder="Todas")
    sel_tie = st.multiselect("Tienda", tiendas, placeholder="Todas")
    st.caption(
        "Se aplican a toda la página. Sin nada elegido se ven todos los datos, "
        "que es lo que pide el enunciado."
    )
    st.caption(f"Práctica de Streamlit · {AUTOR}")
    st.caption(
        f"Sin correspondencia en el catálogo: {int(huerfanos['productos'])} ventas sin producto, "
        f"{int(huerfanos['tiendas'])} sin tienda. Se agrupan como «(sin producto)» / «(sin tienda)»."
    )

condiciones, valores = [], []
if sel_cat:
    condiciones.append(f"categoria IN ({', '.join('?' * len(sel_cat))})")
    valores.extend(sel_cat)
if sel_tie:
    condiciones.append(f"tienda IN ({', '.join('?' * len(sel_tie))})")
    valores.extend(sel_tie)

filtro = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
params = tuple(valores)
hay_filtros = bool(condiciones)

# El mismo filtro para las gráficas 1 a 3, que consultan sales_uuid (alias s) sin
# pasar por la vista. Usa los mismos parámetros y en el mismo orden que `filtro`.
cond_ventas = []
if sel_cat:
    cond_ventas.append(
        "s.product_id IN (SELECT product_id FROM products_uuid\n"
        f"                       WHERE category IN ({', '.join('?' * len(sel_cat))}))"
    )
if sel_tie:
    cond_ventas.append(
        "s.store_id IN (SELECT store_id FROM stores_uuid\n"
        f"                     WHERE store_name IN ({', '.join('?' * len(sel_tie))}))"
    )
# `donde` abre un WHERE propio; `ademas` se suma a un WHERE que ya existe.
donde = ("\nWHERE " + "\n  AND ".join(cond_ventas)) if cond_ventas else ""
ademas = "".join(f"\n  AND {c}" for c in cond_ventas)

# --- KPIs -------------------------------------------------------------------


def euros(valor: float) -> str:
    """10.733,03 €  (separador de miles con punto, decimales con coma)."""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{texto} €"


def barras(df: pd.DataFrame, etiqueta: str, valor: str, titulo: str,
           eje_etiqueta: str, eje_valor: str, detalle: list[alt.Tooltip]) -> alt.Chart:
    """Barras horizontales ordenadas de mayor a menor, con título, ejes y tooltip."""
    return (
        alt.Chart(df, title=titulo)
        .mark_bar(color=COLOR, cornerRadiusEnd=3)
        .encode(
            x=alt.X(f"{valor}:Q", title=eje_valor),
            y=alt.Y(f"{etiqueta}:N", sort="-x", title=eje_etiqueta,
                    axis=alt.Axis(labelLimit=220)),
            tooltip=detalle,
        )
        .properties(height=max(180, 28 * len(df)))
    )


TIP_INGRESOS = alt.Tooltip("ingresos:Q", title="Ingresos (€)", format=",.2f")
TIP_UNIDADES = alt.Tooltip("unidades:Q", title="Unidades", format=",d")


# --- gráficas pedidas en la práctica ----------------------------------------
# Sin filtros enseñan justo lo que fija el enunciado (todos los pedidos, el último
# mes, todo el histórico). Con filtros, lo mismo pero solo de esa categoría o tienda.

COLOR_AVISO = "#c8553d"
# Los rótulos que van fuera de las marcas siguen al tema (claro u oscuro) de la página.
COLOR_TEXTO = "#fafafa" if st.context.theme.type == "dark" else "#31333f"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# 1. Pedidos con la fecha a NULL frente a los que la tienen bien
SQL_FECHAS = """
SELECT CASE WHEN transaction_date IS NULL THEN 'Sin fecha (NULL)'
            ELSE 'Con fecha'
       END      AS estado,
       COUNT(*) AS pedidos
FROM sales_uuid s{donde}
GROUP BY estado
ORDER BY pedidos DESC
"""

# 1b. Control de calidad: filas cuyo identificador de pedido ya ha salido antes
SQL_REPETIDOS = """
SELECT COUNT(*) - COUNT(DISTINCT s.transaction_id) AS repetidos
FROM sales_uuid s{donde}
"""

# 2a. Meses con datos, del más reciente al más antiguo (el primero es el último mes)
SQL_MESES = """
SELECT strftime('%Y-%m', s.transaction_date) AS mes,
       COUNT(*)                              AS pedidos
FROM sales_uuid s
WHERE s.transaction_date IS NOT NULL{ademas}
GROUP BY mes
ORDER BY mes DESC
"""

# 2b. Unidades vendidas de cada producto en cada día de un mes
SQL_DIARIO = """
SELECT date(s.transaction_date)                   AS dia,
       COALESCE(p.product_name, '(sin producto)') AS producto,
       SUM(s.quantity)                            AS unidades
FROM sales_uuid s
LEFT JOIN products_uuid p ON p.product_id = s.product_id
WHERE strftime('%Y-%m', s.transaction_date) = ?{ademas}
GROUP BY dia, producto
ORDER BY dia, unidades DESC
"""

# 3. Categorías vendidas en todo el histórico (sin filtro de fecha: entran las NULL)
SQL_TARTA = """
SELECT COALESCE(p.category, '(sin categoría)') AS categoria,
       COUNT(*)                                AS pedidos,
       SUM(s.quantity)                         AS unidades,
       ROUND(100.0 * SUM(s.quantity)
             / SUM(SUM(s.quantity)) OVER (), 1) AS porcentaje
FROM sales_uuid s
LEFT JOIN products_uuid p ON p.product_id = s.product_id{donde}
GROUP BY categoria
ORDER BY unidades DESC
"""


def mes_legible(mes: str) -> str:
    """'2024-10' -> 'octubre de 2024'."""
    anio, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]} de {anio}"


def porcentaje(valor: float) -> str:
    """16.9 -> '16,9 %'."""
    return f"{valor:.1f}".replace(".", ",") + " %"


def mostrar_sql(sql: str, nota: str | None = None) -> None:
    """Enseña la consulta que hay detrás de una gráfica."""
    st.caption("Consulta SQL empleada")
    st.code(sql.strip(), language="sql")
    if nota:
        st.caption(nota)


def lista_sql(valores_sql: tuple) -> str:
    """('Snacks', 'Dairy') -> "'Snacks', 'Dairy'"."""
    return ", ".join(f"'{v}'" for v in valores_sql)


# Las consultas ya con el filtro puesto, y la nota con los valores de sus `?`.
sql_fechas = SQL_FECHAS.format(donde=donde)
sql_repetidos = SQL_REPETIDOS.format(donde=donde)
sql_meses = SQL_MESES.format(ademas=ademas)
sql_diario = SQL_DIARIO.format(ademas=ademas)
sql_tarta = SQL_TARTA.format(donde=donde)
NOTA_FILTROS = (
    f"Parámetros `?` de los filtros, en orden: {lista_sql(params)}."
    if hay_filtros else None
)

if hay_filtros:
    activos = []
    if sel_cat:
        activos.append("categoría " + ", ".join(sel_cat))
    if sel_tie:
        activos.append("tienda " + ", ".join(sel_tie))
    st.info(
        f"**Filtros activos:** {' · '.join(activos)}. Todas las gráficas muestran "
        "solo esos pedidos. Quítalos en la barra lateral para volver a ver todo.",
        icon=":material/filter_alt:",
    )
else:
    st.caption(
        "Se muestran todos los pedidos. En la barra lateral puedes filtrar la página "
        "entera por categoría y por tienda."
    )


# --- 1. pedidos con y sin fecha ----------------------------------------------

st.header("1. Pedidos con y sin fecha")
fechas = consultar(sql_fechas, params)
total_pedidos = int(fechas["pedidos"].sum())

if total_pedidos == 0:
    st.info("Ningún pedido cumple los filtros elegidos.")
else:
    recuento = dict(zip(fechas["estado"], fechas["pedidos"].astype(int)))
    sin_fecha = recuento.get("Sin fecha (NULL)", 0)
    con_fecha_ok = recuento.get("Con fecha", 0)
    ambito = "que cumplen los filtros" if hay_filtros else "registrados"

    st.markdown(
        f"De los **{total_pedidos} pedidos** {ambito}, **{sin_fecha} no tienen "
        f"fecha** ({porcentaje(100 * sin_fecha / total_pedidos)}) y "
        f"**{con_fecha_ok} la tienen bien** "
        f"({porcentaje(100 * con_fecha_ok / total_pedidos)})."
    )
    base = alt.Chart(
        fechas, title="Número de pedidos según tengan o no fecha registrada"
    ).encode(
        # orden de la consulta (de más a menos pedidos); en una gráfica por capas
        # sort="-y" no se aplica, así que se pasa la lista ya ordenada
        x=alt.X("estado:N", sort=fechas["estado"].tolist(),
                title="Estado de la fecha del pedido",
                axis=alt.Axis(labelAngle=0)),
        y=alt.Y("pedidos:Q", title="Número de pedidos",
                axis=alt.Axis(tickMinStep=1)),
    )
    st.altair_chart(
        (
            base.mark_bar(cornerRadiusEnd=3, size=110).encode(
                color=alt.Color(
                    "estado:N",
                    scale=alt.Scale(domain=["Con fecha", "Sin fecha (NULL)"],
                                    range=[COLOR, COLOR_AVISO]),
                    legend=None,
                ),
                tooltip=[alt.Tooltip("estado:N", title="Estado"),
                         alt.Tooltip("pedidos:Q", title="Pedidos")],
            )
            # el total, encima de la barra: cabe aunque la barra sea muy baja
            + base.mark_text(dy=-10, fontSize=16, fontWeight="bold",
                             color=COLOR_TEXTO).encode(text="pedidos:Q")
        ).properties(height=340),
        width="stretch",
    )
    repetidos = int(consultar(sql_repetidos, params).iloc[0]["repetidos"])
    if repetidos:
        st.caption(
            f"Aviso sobre los datos: {repetidos} fila(s) repiten el identificador "
            "(`transaction_id`) de otro pedido. La gráfica cuenta las "
            f"{total_pedidos} filas tal como están en la tabla; identificadores "
            f"distintos hay {total_pedidos - repetidos}."
        )
mostrar_sql(sql_fechas, NOTA_FILTROS)

# --- 2. unidades por producto y día del último mes ---------------------------

st.header("2. Unidades vendidas por producto y día en el último mes")
meses = consultar(sql_meses, params)

if meses.empty:
    st.info(
        "Ningún pedido con fecha cumple los filtros elegidos, así que no hay un "
        "último mes que mostrar."
        if hay_filtros
        else "Ningún pedido tiene fecha, así que no hay un último mes que mostrar."
    )
else:
    ultimo_mes = meses.iloc[0]["mes"]
    mes_sel = st.selectbox(
        "Mes",
        meses["mes"].tolist(),
        index=0,
        format_func=lambda m: mes_legible(m)
        + (" (último mes con datos)" if m == ultimo_mes else ""),
        help="Por defecto, el último mes con datos. Puedes elegir otro para comparar.",
    )
    diario = consultar(sql_diario, (mes_sel, *params))
    # El eje lleva todos los días del mes, también los que no tuvieron ventas.
    anio_sel, num_mes = (int(parte) for parte in mes_sel.split("-"))
    dias_mes = [f"{mes_sel}-{d:02d}"
                for d in range(1, calendar.monthrange(anio_sel, num_mes)[1] + 1)]
    pedidos_mes = int(meses.loc[meses["mes"] == mes_sel, "pedidos"].iloc[0])

    st.markdown(
        f"En **{mes_legible(mes_sel)}** se vendieron "
        f"**{int(diario['unidades'].sum())} unidades** de "
        f"{diario['producto'].nunique()} producto(s), repartidas en "
        f"{diario['dia'].nunique()} día(s) y {pedidos_mes} pedido(s)."
    )
    if mes_sel == ultimo_mes and pedidos_mes <= 3:
        st.info(
            f"El último mes con datos solo tiene {pedidos_mes} pedido(s), por eso "
            "la gráfica sale casi vacía. Elige otro mes arriba para comparar."
        )
    st.altair_chart(
        alt.Chart(
            diario,
            title=f"Unidades vendidas de cada producto por día · {mes_legible(mes_sel)}",
        )
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X(
                "dia:O",
                title=f"Día del mes ({mes_legible(mes_sel)})",
                scale=alt.Scale(domain=dias_mes),
                axis=alt.Axis(labelAngle=0,
                              labelExpr="toNumber(slice(datum.label, 8))"),
            ),
            y=alt.Y("unidades:Q", title="Unidades vendidas",
                    axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("producto:N", title="Producto",
                            scale=alt.Scale(scheme="tableau20")),
            order=alt.Order("unidades:Q", sort="descending"),
            tooltip=[alt.Tooltip("dia:O", title="Día"),
                     alt.Tooltip("producto:N", title="Producto"),
                     TIP_UNIDADES],
        )
        .properties(height=340),
        width="stretch",
    )
    mostrar_sql(
        sql_diario,
        f"Parámetros `?`, en orden: {lista_sql((mes_sel, *params))}. El último mes "
        "con datos es la primera fila de esta otra consulta:",
    )
    st.code(sql_meses.strip(), language="sql")

# --- 3. categorías vendidas en todo el histórico -----------------------------

st.header("3. Categorías de producto vendidas en todo el histórico")
tarta = consultar(sql_tarta, params)

if tarta.empty:
    st.info("Ningún pedido cumple los filtros elegidos.")
else:
    # Solo se rotulan las porciones grandes; el resto se lee en la leyenda y el tooltip.
    tarta["etiqueta"] = tarta["porcentaje"].map(lambda v: porcentaje(v) if v >= 4 else "")
    orden = tarta["categoria"].tolist()
    # «(sin categoría)» agrupa productos que no están en el catálogo: no es una categoría.
    es_real = tarta["categoria"] != "(sin categoría)"
    n_cat = int(es_real.sum())
    uds_sin_cat = int(tarta.loc[~es_real, "unidades"].sum())
    lider = tarta[es_real].iloc[0] if n_cat else tarta.iloc[0]

    st.markdown(
        f"Se han vendido productos de **{n_cat} "
        f"{'categoría' if n_cat == 1 else 'categorías'}**, "
        f"**{int(tarta['unidades'].sum())} unidades** en total, contando también los "
        f"pedidos sin fecha. La que más vende es **{lider['categoria']}**, con "
        f"{int(lider['unidades'])} unidades ({porcentaje(lider['porcentaje'])})."
        + (
            f" Otras {uds_sin_cat} unidades son de productos que no están en el "
            "catálogo y salen como «(sin categoría)»."
            if uds_sin_cat else ""
        )
    )
    base = alt.Chart(
        tarta,
        title=alt.TitleParams(
            "Unidades vendidas por categoría (incluye pedidos sin fecha)", frame="bounds"
        ),
    ).encode(
        theta=alt.Theta("unidades:Q", stack=True),
        order=alt.Order("unidades:Q", sort="descending"),
    )
    st.altair_chart(
        (
            base.mark_arc(outerRadius=140, stroke="#ffffff", strokeWidth=1).encode(
                color=alt.Color(
                    "categoria:N",
                    sort=orden,
                    scale=alt.Scale(scheme="tableau20"),
                    legend=alt.Legend(title="Categoría", labelLimit=220, rowPadding=3),
                ),
                tooltip=[alt.Tooltip("categoria:N", title="Categoría"),
                         TIP_UNIDADES,
                         alt.Tooltip("porcentaje:Q", title="% de las unidades"),
                         alt.Tooltip("pedidos:Q", title="Pedidos")],
            )
            + base.mark_text(radius=164, fontSize=12, color=COLOR_TEXTO).encode(
                text="etiqueta:N", detail="categoria:N"
            )
        ).properties(height=440),
        width="stretch",
    )
mostrar_sql(
    sql_tarta,
    "No hay filtro de fecha, así que entran también los pedidos con la fecha a NULL."
    + (f" {NOTA_FILTROS}" if NOTA_FILTROS else ""),
)

st.divider()
st.header("4. Panel general de ventas")

kpis = consultar(SQL_KPIS.format(filtro=filtro), params).iloc[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Ingresos", euros(kpis["ingresos"]))
c2.metric("Transacciones", f"{int(kpis['transacciones']):,}".replace(",", "."))
c3.metric("Unidades", f"{int(kpis['unidades']):,}".replace(",", "."))
c4.metric("Ticket medio", euros(kpis["ticket"]))

# --- evolución mensual ------------------------------------------------------

st.subheader("Evolución mensual")
# el filtro mensual usa las mismas condiciones, ya dentro de v
mensual = consultar(
    SQL_MENSUAL.format(cond=(" AND ".join(condiciones) or "1=1")), params
)

if mensual.empty:
    st.info("No hay ventas con fecha para los filtros elegidos.")
else:
    st.altair_chart(
        alt.Chart(mensual, title="Ingresos por mes (cantidad × precio)")
        .mark_bar(color=COLOR, cornerRadiusEnd=3)
        .encode(
            x=alt.X("mes:O", title="Mes (año-mes)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("ingresos:Q", title="Ingresos (€)"),
            tooltip=[
                alt.Tooltip("mes:O", title="Mes"),
                TIP_INGRESOS,
                alt.Tooltip("transacciones:Q", title="Transacciones"),
            ],
        )
        .properties(height=300),
        width="stretch",
    )

    con_fecha = int(mensual["transacciones"].sum())
    total_filas = int(kpis["transacciones"])  # las ventas que cumplen los filtros
    st.caption(
        f"{con_fecha} de {total_filas} ventas tienen fecha; el resto no entra en la evolución mensual."
    )

# --- detalle ----------------------------------------------------------------

izq, der = st.columns([3, 2])

with izq:
    st.subheader("Top 10 productos por ingresos")
    productos = consultar(SQL_PRODUCTOS.format(filtro=filtro), params)
    grafica, datos = st.tabs(["Gráfica", "Datos"])
    with grafica:
        st.altair_chart(
            barras(
                productos, "producto", "ingresos",
                "Los 10 productos que más ingresan",
                "Producto", "Ingresos (€)",
                [alt.Tooltip("producto:N", title="Producto"),
                 alt.Tooltip("categoria:N", title="Categoría"),
                 TIP_INGRESOS, TIP_UNIDADES],
            ),
            width="stretch",
        )
    with datos:
        st.dataframe(
            productos,
            hide_index=True,
            width="stretch",
            column_config={
                "ingresos": st.column_config.NumberColumn("Ingresos", format="euro"),
                "unidades": st.column_config.NumberColumn("Unidades", format="%d"),
            },
        )

with der:
    st.subheader("Ingresos por categoría")
    categorias_df = consultar(SQL_CATEGORIAS.format(filtro=filtro), params)
    grafica, datos = st.tabs(["Gráfica", "Datos"])
    with grafica:
        st.altair_chart(
            barras(
                categorias_df, "categoria", "ingresos",
                "Reparto de ingresos por categoría",
                "Categoría", "Ingresos (€)",
                [alt.Tooltip("categoria:N", title="Categoría"),
                 TIP_INGRESOS,
                 alt.Tooltip("ventas:Q", title="Ventas")],
            ),
            width="stretch",
        )
    with datos:
        st.dataframe(
            categorias_df,
            hide_index=True,
            width="stretch",
            column_config={
                "ingresos": st.column_config.NumberColumn("Ingresos", format="euro"),
                "ventas": st.column_config.NumberColumn("Ventas", format="%d"),
            },
        )

# --- consultas de clase (tarea 6/11/2025) ----------------------------------

st.subheader("Consultas de clase")
st.caption("Tomadas de `tarea_6-11-2025.sql`, aplicadas aquí a la misma base de datos.")

vista = st.segmented_control(
    "Consulta de la tarea",
    ["Ventas por tienda", "Más de N unidades", "Catálogo por categoría"],
    default="Ventas por tienda",
    label_visibility="collapsed",
)
vista = vista or "Ventas por tienda"

if vista == "Ventas por tienda":
    tiendas_df = consultar(SQL_TIENDAS.format(filtro=filtro), params)
    st.altair_chart(
        barras(
            tiendas_df, "tienda", "ingresos",
            "Total vendido por tienda (tarea nº 7)",
            "Tienda", "Ingresos (€)",
            [alt.Tooltip("tienda:N", title="Tienda"),
             alt.Tooltip("ciudad:N", title="Ciudad"),
             TIP_INGRESOS, TIP_UNIDADES,
             alt.Tooltip("ventas:Q", title="Ventas")],
        ),
        width="stretch",
    )
    st.dataframe(
        tiendas_df,
        hide_index=True,
        width="stretch",
        column_config={
            "ingresos": st.column_config.NumberColumn("Ingresos", format="euro"),
            "unidades": st.column_config.NumberColumn("Unidades", format="%d"),
            "ventas": st.column_config.NumberColumn("Ventas", format="%d"),
        },
    )

elif vista == "Más de N unidades":
    minimo = st.slider("Enseñar los productos con más de estas unidades vendidas",
                       1, 50, 10, step=1)
    unidades_df = consultar(
        SQL_MIN_UNIDADES.format(filtro=filtro), (*valores, minimo)
    )
    if unidades_df.empty:
        st.info(f"Ningún producto supera las {minimo} unidades con los filtros actuales.")
    else:
        st.altair_chart(
            barras(
                unidades_df, "producto", "unidades",
                f"Productos con más de {minimo} unidades vendidas (tarea nº 8)",
                "Producto", "Unidades vendidas",
                [alt.Tooltip("producto:N", title="Producto"), TIP_UNIDADES],
            ),
            width="stretch",
        )
        st.dataframe(
            unidades_df,
            hide_index=True,
            width="stretch",
            column_config={"unidades": st.column_config.NumberColumn("Unidades", format="%d")},
        )
        st.caption(f"{len(unidades_df)} productos con más de {minimo} unidades (agrupado por nombre).")

else:
    por_defecto = categorias.index("Snacks") if "Snacks" in categorias else 0
    cat_sel = st.selectbox("Categoría", categorias, index=por_defecto)
    st.dataframe(
        consultar(SQL_CATALOGO, (cat_sel,)),
        hide_index=True,
        width="stretch",
    )
    st.caption("Catálogo completo de la categoría: no le afectan los filtros de la barra lateral.")

# --- las consultas, a la vista ---------------------------------------------

with st.expander("Ver las consultas SQL"):
    st.markdown("**KPIs**")
    st.code(SQL_KPIS.format(filtro=filtro).strip(), language="sql")
    st.markdown("**Evolución mensual**")
    st.code(SQL_MENSUAL.format(cond=(" AND ".join(condiciones) or "1=1")).strip(), language="sql")
    st.markdown("**Top productos**")
    st.code(SQL_PRODUCTOS.format(filtro=filtro).strip(), language="sql")
    st.markdown("**Tarea nº 7 — ventas por tienda**")
    st.code(SQL_TIENDAS.format(filtro=filtro).strip(), language="sql")
    st.markdown("**Tarea nº 8 — más de N unidades (HAVING)**")
    st.code(SQL_MIN_UNIDADES.format(filtro=filtro).strip(), language="sql")
    st.markdown("**Tarea nº 2 — catálogo por categoría**")
    st.code(SQL_CATALOGO.strip(), language="sql")
    if params:
        st.caption(f"Parámetros aplicados: {params}")
