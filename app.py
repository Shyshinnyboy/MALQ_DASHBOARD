"""MALQ · panel de ventas sobre SQLite (Streamlit).

Consulta la base de datos de prueba (data/test.db) y enseña las tres gráficas
que pide el enunciado, cada una con la consulta SQL de la que sale:

1. Pedidos con la fecha a NULL frente a los que la tienen bien.
2. Unidades vendidas de cada producto en cada día del último mes con datos.
3. Reparto por categoría de todo el histórico, incluidos los pedidos sin fecha.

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
COLOR_AVISO = "#c8553d"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

st.set_page_config(page_title=f"Panel de ventas · {AUTOR}", layout="centered")
st.title(f"Panel de ventas · {AUTOR}")
st.caption(
    "Práctica de Streamlit · datos de `data/test.db` "
    "(tablas sales_uuid y products_uuid)"
)

# Los rótulos que van fuera de las marcas siguen al tema (claro u oscuro) de la página.
COLOR_TEXTO = "#fafafa" if st.context.theme.type == "dark" else "#31333f"


# --- acceso a datos ---------------------------------------------------------


@st.cache_data(show_spinner=False)
def consultar(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Ejecuta una consulta de solo lectura y devuelve un DataFrame."""
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(sql, con, params=list(params))
    finally:
        con.close()


if not DB.exists():
    st.error(f"No encuentro la base de datos en {DB}. Añádela a la carpeta data/.")
    st.stop()


# --- consultas --------------------------------------------------------------

# 1. Pedidos con la fecha a NULL frente a los que la tienen bien
SQL_FECHAS = """
SELECT CASE WHEN transaction_date IS NULL THEN 'Sin fecha (NULL)'
            ELSE 'Con fecha'
       END      AS estado,
       COUNT(*) AS pedidos
FROM sales_uuid
GROUP BY estado
ORDER BY pedidos DESC
"""

# 1b. Control de calidad: filas cuyo identificador de pedido ya ha salido antes
SQL_REPETIDOS = """
SELECT COUNT(*) - COUNT(DISTINCT transaction_id) AS repetidos
FROM sales_uuid
"""

# 2a. Meses con datos, del más reciente al más antiguo (el primero es el último mes)
SQL_MESES = """
SELECT strftime('%Y-%m', transaction_date) AS mes,
       COUNT(*)                            AS pedidos
FROM sales_uuid
WHERE transaction_date IS NOT NULL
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
WHERE strftime('%Y-%m', s.transaction_date) = ?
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
LEFT JOIN products_uuid p ON p.product_id = s.product_id
GROUP BY categoria
ORDER BY unidades DESC
"""


# --- ayudas -----------------------------------------------------------------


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


TIP_UNIDADES = alt.Tooltip("unidades:Q", title="Unidades", format=",d")


# --- 1. pedidos con y sin fecha ----------------------------------------------

st.header("1. Pedidos con y sin fecha")
fechas = consultar(SQL_FECHAS)
total_pedidos = int(fechas["pedidos"].sum())

if total_pedidos == 0:
    st.info("La tabla de ventas está vacía.")
else:
    recuento = dict(zip(fechas["estado"], fechas["pedidos"].astype(int)))
    sin_fecha = recuento.get("Sin fecha (NULL)", 0)
    con_fecha = recuento.get("Con fecha", 0)

    st.markdown(
        f"De los **{total_pedidos} pedidos** registrados, **{sin_fecha} no tienen "
        f"fecha** ({porcentaje(100 * sin_fecha / total_pedidos)}) y "
        f"**{con_fecha} la tienen bien** "
        f"({porcentaje(100 * con_fecha / total_pedidos)})."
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
            # el total, encima de cada barra
            + base.mark_text(dy=-10, fontSize=16, fontWeight="bold",
                             color=COLOR_TEXTO).encode(text="pedidos:Q")
        ).properties(height=340),
        width="stretch",
    )
    repetidos = int(consultar(SQL_REPETIDOS).iloc[0]["repetidos"])
    if repetidos:
        st.caption(
            f"Aviso sobre los datos: {repetidos} fila(s) repiten el identificador "
            "(`transaction_id`) de otro pedido. La gráfica cuenta las "
            f"{total_pedidos} filas tal como están en la tabla; identificadores "
            f"distintos hay {total_pedidos - repetidos}."
        )
mostrar_sql(SQL_FECHAS)

# --- 2. unidades por producto y día del último mes ---------------------------

st.header("2. Unidades vendidas por producto y día en el último mes")
meses = consultar(SQL_MESES)

if meses.empty:
    st.info("Ningún pedido tiene fecha, así que no hay un último mes que mostrar.")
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
    diario = consultar(SQL_DIARIO, (mes_sel,))
    pedidos_mes = int(meses.loc[meses["mes"] == mes_sel, "pedidos"].iloc[0])
    # El eje lleva todos los días del mes, también los que no tuvieron ventas.
    anio_sel, num_mes = (int(parte) for parte in mes_sel.split("-"))
    dias_mes = [f"{mes_sel}-{d:02d}"
                for d in range(1, calendar.monthrange(anio_sel, num_mes)[1] + 1)]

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
        SQL_DIARIO,
        f"Parámetro `?` = '{mes_sel}'. El último mes con datos es la primera fila "
        "de esta otra consulta:",
    )
    st.code(SQL_MESES.strip(), language="sql")

# --- 3. categorías vendidas en todo el histórico -----------------------------

st.header("3. Categorías de producto vendidas en todo el histórico")
tarta = consultar(SQL_TARTA)

if tarta.empty:
    st.info("La tabla de ventas está vacía.")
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
    SQL_TARTA,
    "No hay filtro de fecha, así que entran también los pedidos con la fecha a NULL.",
)
