# MALQ Dashboard

Panel de ventas hecho con **Streamlit** sobre una base de datos **SQLite**. Convierte las
consultas SQL de clase en una página interactiva con indicadores, gráficas y tablas.

![Vista del panel: indicadores y evolución mensual de ingresos](docs/captura.png)

## Contenido

- [Descripción del proyecto](#descripción-del-proyecto)
- [Instalación](#instalación)
- [Ejecución](#ejecución)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Flujo de trabajo con Git](#flujo-de-trabajo-con-git)
- [Autor](#autor)

## Descripción del proyecto

La aplicación lee `data/test.db` (tablas `sales_uuid`, `products_uuid` y `stores_uuid`) en
modo solo lectura y muestra:

| Sección | Qué enseña |
| --- | --- |
| Indicadores | Ingresos, número de transacciones, unidades vendidas y ticket medio. |
| Evolución mensual | Gráfica de barras con los ingresos de cada mes. |
| Top 10 productos | Los productos que más ingresan, en gráfica y en tabla. |
| Ingresos por categoría | Reparto de las ventas entre categorías. |
| Consultas de clase | Tres consultas de la tarea del 6/11: ventas por tienda, productos con más de *N* unidades (`HAVING`) y catálogo de una categoría. |
| Consultas SQL | El SQL exacto que hay detrás de cada resultado, con los filtros aplicados. |

Los filtros de **categoría** y **tienda** de la barra lateral afectan a todo el panel. Cada
gráfica lleva título, ejes rotulados y un *tooltip* con el detalle al pasar el ratón.

Dos detalles de los datos que el panel avisa en pantalla en lugar de esconder:

- Solo 94 de las 201 ventas tienen fecha, así que la evolución mensual se calcula con esas.
- Algunas ventas apuntan a productos o tiendas que no están en el catálogo; se agrupan como
  «(sin producto)» y «(sin tienda)».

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
