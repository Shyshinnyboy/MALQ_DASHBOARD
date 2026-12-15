# MALQ Dashboard

Panel de ventas hecho con **Streamlit** sobre una base de datos **SQLite**. Convierte las
consultas SQL de clase en una página interactiva con indicadores, gráficas y tablas.

![Vista del panel: título con el autor y gráfica de pedidos con y sin fecha](docs/captura.png)

## Contenido

- [Descripción del proyecto](#descripción-del-proyecto)
- [Instalación](#instalación)
- [Ejecución](#ejecución)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Flujo de trabajo con Git](#flujo-de-trabajo-con-git)
- [Autor](#autor)

## Descripción del proyecto

La aplicación lee `data/test.db` (tablas `sales_uuid`, `products_uuid` y `stores_uuid`) en
modo solo lectura. Está pensada para alguien sin conocimientos técnicos: cada sección empieza
con una frase que resume el dato, sigue con la gráfica y termina con la consulta SQL de la
que sale.

| Sección | Qué enseña |
| --- | --- |
| 1. Pedidos con y sin fecha | Barras con cuántos pedidos tienen la fecha a `NULL` y cuántos la tienen bien. |
| 2. Unidades por producto y día | Barras apiladas con las unidades vendidas de cada producto en cada día del último mes con datos. |
| 3. Categorías vendidas | Tarta con el reparto por categoría de todo el histórico, incluidos los pedidos sin fecha. |
| 4. Panel general | Indicadores, evolución mensual, top 10 de productos, ingresos por categoría y tres consultas de la tarea de SQL. |

Todas las gráficas llevan título, ejes rotulados y un *tooltip* con el detalle al pasar el
ratón.

Los filtros de la barra lateral (categoría y tienda) se aplican a **toda la página**. Sin
nada elegido se ven todos los datos, que es lo que pide el enunciado; al elegir algo, un
aviso arriba dice qué filtros hay activos y cada consulta SQL se muestra con su filtro.

Tres detalles de los datos que el panel avisa en pantalla en lugar de esconder:

- El último mes con datos (enero de 2026) solo tiene un pedido, así que la gráfica de la
  sección 2 sale casi vacía. Un desplegable permite ver cualquier otro mes.
- Algunas ventas apuntan a productos o tiendas que no están en el catálogo; se agrupan como
  «(sin producto)», «(sin categoría)» y «(sin tienda)».
- Un pedido aparece dos veces con el mismo `transaction_id`: una sin fecha y otra con fecha
  de enero de 2026. Las gráficas cuentan las 201 filas tal como están en la tabla.

## Instalación

Solo hace falta [uv](https://docs.astral.sh/uv/getting-started/installation/); él se encarga de
descargar Python 3.13 y las dependencias. Para la opción con contenedor hace falta
[podman](https://podman.io/docs/installation).

```bash
git clone https://github.com/Shyshinnyboy/MALQ_DASHBOARD.git
cd MALQ_DASHBOARD
uv sync
```

`uv sync` crea el entorno virtual `.venv` con las versiones exactas de `uv.lock`. Es opcional:
`uv run` lo hace solo la primera vez si aún no existe.

## Ejecución

### Con uv

```bash
uv run streamlit run app.py
```

La página queda en <http://localhost:8501>. Para parar, `Ctrl+C`.

### Con podman

```bash
podman build -t malq-dashboard .
podman run --rm -p 8501:8501 malq-dashboard
```

La página queda en la misma dirección, <http://localhost:8501>. Para parar, `Ctrl+C`.

Si el puerto 8501 ya está ocupado, publica otro del lado del host (por ejemplo
`-p 8080:8501`) y abre <http://localhost:8080>.

## Estructura del repositorio

```
app.py            página de Streamlit: consultas SQL, gráficas y tablas
data/test.db      base de datos SQLite de prueba
src/              paquete Python del proyecto
pyproject.toml    metadatos y dependencias
uv.lock           versiones exactas de las dependencias
Dockerfile        imagen para ejecutar la práctica con podman
```

## Flujo de trabajo con Git

- `main` contiene la versión entregable.
- `dev` es la rama de integración.
- Cada desarrollo va en su propia rama (`feature/…`, `docs/…`), que sale de `dev` y vuelve a
  ella mediante una *pull request*. Cuando `dev` está probada, se lleva a `main` con otra.

```bash
git switch dev && git pull
git switch -c feature/mi-cambio
# ...cambios y commits...
git push -u origin feature/mi-cambio   # y se abre la pull request hacia dev
```

## Autor

Manuel Landeira — práctica evaluable de Streamlit.
