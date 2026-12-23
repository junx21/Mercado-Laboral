"""Genera las tablas y los gráficos de resultados/.

Uso: python -m mercado_laboral.analizar
"""
import ast
import pathlib

import matplotlib
import pandas as pd
import requests

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DATOS, RESULTADOS = RAIZ / "datos", RAIZ / "resultados"
URL_HISTORICO = "https://huggingface.co/datasets/lukebarousse/data_jobs/resolve/main/data_jobs.csv"
AZUL, TINTA, GRIS = "#257de0", "#191919", "#666666"
RAMPA = LinearSegmentedColormap.from_list("azul", ["#ffffff", "#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"])
NOMBRES = {"sql": "SQL", "aws": "AWS", "gcp": "GCP", "power bi": "Power BI", "pyspark": "PySpark", "nosql": "NoSQL", "sas": "SAS", "bigquery": "BigQuery"}
PUESTOS_2023 = ["Data Engineer", "Data Scientist", "Data Analyst", "Machine Learning Engineer"]
MIN_OFERTAS = 5

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": TINTA, "axes.labelcolor": GRIS,
                     "xtick.color": GRIS, "ytick.color": TINTA, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.bottom": False, "axes.edgecolor": "#cccccc", "savefig.dpi": 160, "savefig.bbox": "tight"})


def cargar_historico():
    ruta = DATOS / "data_jobs.csv"
    if not ruta.exists():
        DATOS.mkdir(exist_ok=True)
        with requests.get(URL_HISTORICO, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(ruta, "wb") as f:
                for trozo in r.iter_content(1 << 20):
                    f.write(trozo)
    df = pd.read_csv(ruta, low_memory=False)
    df = df[df.job_country == "Spain"]
    # La misma oferta aparece republicada en varios portales
    df = df.drop_duplicates(["job_title", "company_name", "job_location"]).copy()
    df["puesto"] = df.job_title_short.str.replace("Senior ", "", regex=False)
    df["habilidades"] = df.job_skills.map(lambda x: [NOMBRES.get(h, h.capitalize()) for h in ast.literal_eval(x)] if isinstance(x, str) else [])
    return df


def cargar_actual():
    ruta = max(DATOS.glob("ofertas_*.json"))
    df = pd.read_json(ruta)
    return df[df.ambito == "España"], ruta.stem.removeprefix("ofertas_")


def porcentaje_habilidades(df):
    """% de ofertas que piden cada habilidad, sobre las que mencionan al menos una."""
    con_datos = df[df.habilidades.str.len() > 0]
    return con_datos.habilidades.map(set).map(list).explode().value_counts() / len(con_datos) * 100, len(con_datos)


def pie(ax, nota, puntos):
    ax.annotate(nota, (0, 0), xytext=(0, -puntos), xycoords="axes fraction", textcoords="offset points", va="top", color=GRIS, fontsize=8.5)


def recortar(texto, largo):
    texto = texto.strip()
    return texto if len(texto) <= largo else texto[:largo - 1].rstrip() + "…"


def barras(serie, titulo, nota, ruta):
    serie = serie[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(serie) + 1.2))
    ax.barh(serie.index, serie.values, color=AZUL, height=0.62)
    for i, v in enumerate(serie.values):
        ax.text(v + serie.max() * 0.012, i, f"{v:.0f} %", va="center", color=GRIS, fontsize=9)
    ax.set_ylim(-0.6, len(serie) - 0.4)
    ax.set_xticks([])
    ax.tick_params(length=0)
    ax.set_title(titulo, loc="left", fontsize=13, fontweight="bold", pad=12, x=0)
    pie(ax, nota, 14)
    fig.savefig(ruta)
    plt.close(fig)


def mapa(tabla, titulo, nota, ruta):
    fig, ax = plt.subplots(figsize=(8, 0.4 * len(tabla) + 1.4))
    ax.imshow(tabla.values, cmap=RAMPA, vmin=0, vmax=85, aspect="auto")
    for i in range(tabla.shape[0]):
        for j in range(tabla.shape[1]):
            v = tabla.iat[i, j]
            ax.text(j, i, f"{v:.0f} %", ha="center", va="center", fontsize=9, color="white" if v > 45 else TINTA)
    ax.set_xticks(range(tabla.shape[1]), [c.replace("Machine Learning", "ML") for c in tabla.columns])
    ax.set_yticks(range(tabla.shape[0]), tabla.index)
    ax.xaxis.tick_top()
    ax.tick_params(length=0, labelcolor=TINTA)
    ax.set_xticks([x - 0.5 for x in range(1, tabla.shape[1])], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, tabla.shape[0])], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", length=0)
    ax.spines[:].set_visible(False)
    ax.set_title(titulo, loc="left", fontsize=13, fontweight="bold", pad=28)
    pie(ax, nota, 14)
    fig.savefig(ruta)
    plt.close(fig)


def grafico_salarios(sal, nota, ruta):
    sal = sal.sort_values("medio")
    fig, ax = plt.subplots(figsize=(8, 0.24 * len(sal) + 1.4))
    ax.hlines(range(len(sal)), sal.salario_min / 1000, sal.salario_max / 1000, color="#84b9f3", linewidth=4)
    ax.scatter(sal.medio / 1000, range(len(sal)), color=AZUL, s=34, zorder=3, edgecolor="white", linewidth=1)
    ax.set_yticks(range(len(sal)), [f"{recortar(e, 22)} · {recortar(t, 44)}" for e, t in zip(sal.empresa, sal.titulo)], fontsize=8)
    ax.set_xlabel("Miles de euros brutos al año (punto: centro del rango)")
    ax.set_ylim(-0.8, len(sal) - 0.2)
    ax.grid(axis="x", color="#eeeeee")
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_title("Salarios publicados en ofertas de datos para España", loc="left", fontsize=13, fontweight="bold", pad=12)
    pie(ax, nota, 44)
    fig.savefig(ruta)
    plt.close(fig)


def main():
    RESULTADOS.mkdir(exist_ok=True)
    historico = cargar_historico()
    actual, fecha = cargar_actual()

    pct23 = {p: porcentaje_habilidades(historico[historico.puesto == p])[0] for p in PUESTOS_2023}
    general23, n23 = porcentaje_habilidades(historico)
    tabla23 = pd.DataFrame(pct23).reindex(general23.index).fillna(0).round(1)
    tabla23.insert(0, "Total", general23.round(1))
    tabla23.rename_axis("habilidad").to_csv(RESULTADOS / "habilidades_2023.csv")
    mapa(tabla23.drop(columns="Total").head(16), "Habilidades pedidas por puesto en España, 2023",
         f"Base: {n23:,} ofertas sin repetidos con alguna habilidad detectada. Fuente: data_jobs (Luke Barousse).".replace(",", "."),
         RESULTADOS / "habilidades_por_puesto_2023.png")

    general, n = porcentaje_habilidades(actual)
    tabla = general.round(1).rename("Total").to_frame()
    for puesto, grupo in actual.groupby("puesto"):
        tabla[puesto] = porcentaje_habilidades(grupo)[0].round(1)
    tabla.fillna(0).rename_axis("habilidad").to_csv(RESULTADOS / "habilidades_actual.csv")
    barras(general.head(20), "Lo que piden las ofertas de datos abiertas en España",
           f"Base: {n} ofertas recogidas el {fecha} con alguna habilidad detectada.", RESULTADOS / "habilidades_actual.png")

    sal = actual[actual.salario_min.notna()].copy()
    sal["medio"] = (sal.salario_min + sal.salario_max) / 2
    grafico_salarios(sal, f"{len(sal)} de {len(actual)} ofertas recogidas el {fecha} publican salario en euros.", RESULTADOS / "salarios.png")
    resumen = sal.groupby("puesto").medio.agg(ofertas="size", mediana="median").query("ofertas >= @MIN_OFERTAS").round(0)
    resumen.to_csv(RESULTADOS / "salarios_por_puesto.csv")

    print(f"2023: {len(historico)} ofertas únicas ({n23} con habilidades)\n", historico.job_via.value_counts().head(8).to_string())
    con_salario = historico[historico.salary_year_avg.notna()]
    print("Salarios 2023:", len(con_salario), "de los que vienen de Ai-Jobs.net:", (con_salario.job_via == "via Ai-Jobs.net").sum())
    print(tabla23.head(12), "\n")
    print(f"{fecha}: {len(actual)} ofertas, {n} con habilidades, {actual.empresa.nunique()} empresas")
    for c in ("fuente", "puesto", "nivel"):
        print(actual[c].value_counts().to_string(), "\n")
    print(tabla.head(25).to_string(), "\n", resumen, "\nMediana global", sal.medio.median(), sal.groupby("nivel").medio.agg(["size", "median"]))


if __name__ == "__main__":
    main()
