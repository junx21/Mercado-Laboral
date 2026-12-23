import pandas as pd
import pytest

from mercado_laboral.recoger import procesar, rango_eur
from mercado_laboral.texto import clasificar_nivel, clasificar_puesto, extraer_habilidades, extraer_salario, limpiar_html


@pytest.mark.parametrize("titulo, puesto", [
    ("Senior Data Engineer - Platform", "Data Engineer"),
    ("Ingeniero/a de Datos", "Data Engineer"),
    ("Científica de datos", "Data Scientist"),
    ("Staff Data Scientist, Experimentation", "Data Scientist"),
    ("Senior Analytics Engineer", "Analytics Engineer"),
    ("Lead AI Engineer", "Ingeniero de ML / IA"),
    ("Consultor Power BI", "Data Analyst / BI"),
    ("AI Senior Designer", None),
    ("Data Center Technician", None),
    ("Account Executive", None),
    ("CAD Design Engineer - AI Evaluation - AI Trainer", None),
])
def test_clasificar_puesto(titulo, puesto):
    assert clasificar_puesto(titulo) == puesto


@pytest.mark.parametrize("texto, si, no", [
    ("Python, SQL y R. Nivel alto de inglés", {"Python", "SQL", "R", "Inglés"}, set()),
    ("Our R&D team uses JavaScript", set(), {"R", "Java"}),
    ("MySQL and digital tools", set(), {"SQL", "Git"}),
    ("You will excel at storage", set(), {"Excel", "RAG"}),
    ("Advanced Excel, RAG and LLMs", {"Excel", "RAG", "LLM"}, set()),
])
def test_extraer_habilidades(texto, si, no):
    encontradas = set(extraer_habilidades(texto))
    assert si <= encontradas
    assert not no & encontradas


@pytest.mark.parametrize("texto, salario", [
    ("Salario: 35.000 - 45.000 € brutos", (35000, 45000)),
    ("€60,000 to €80,000 per year", (60000, 80000)),
    ("entre 40k y 50k€", (40000, 50000)),
    ("$120,000 - $150,000", None),
    ("de 2019 a 2024, 10.000 empleados", None),
    ("facturamos 100.000 - 900.000 €", None),
])
def test_extraer_salario(texto, salario):
    assert extraer_salario(texto) == salario


@pytest.mark.parametrize("titulo, nivel", [
    ("Data & BI Junior", "Prácticas / Junior"),
    ("Sr Data Analyst", "Senior o superior"),
    ("Data Engineer", "Sin indicar"),
])
def test_clasificar_nivel(titulo, nivel):
    assert clasificar_nivel(titulo) == nivel


def test_limpiar_html_con_doble_escape():
    assert limpiar_html("&lt;p&gt;Python &amp;amp; SQL&lt;/p&gt;") == "Python & SQL"


def test_rango_eur_solo_acepta_euros_anuales():
    assert rango_eur(1, 2, "EUR", "annual") == (1, 2)
    assert rango_eur(1, 2, "USD", "annual") is None
    assert rango_eur(1, 2, "EUR", "monthly") is None


def test_procesar_filtra_y_quita_repetidos():
    fila = dict(fuente="x", empresa="Acme", titulo="Data Engineer", lugar="Madrid", url="", descripcion="SQL", salario=None)
    df = procesar(pd.DataFrame([fila, {**fila, "empresa": "ACME", "fuente": "y"}, {**fila, "lugar": "Berlin"}, {**fila, "titulo": "Chef"}]))
    assert len(df) == 1
    assert df.habilidades[0] == ["SQL"]


def test_procesar_separa_espana_de_remoto_internacional():
    base = dict(fuente="x", empresa="Acme", url="", descripcion="", salario=None)
    df = procesar(pd.DataFrame([
        {**base, "titulo": "Data Engineer", "lugar": "Barcelona; Spain"},
        {**base, "titulo": "Data Scientist", "lugar": "; ".join(["Spain", "France", "Italy", "Poland", "Austria", "Malta"])},
    ]))
    assert df.ambito.tolist() == ["España", "Remoto internacional"]
