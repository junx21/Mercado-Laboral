import json

import pandas as pd
import pytest

from mercado_laboral import actualizar
from mercado_laboral.recoger import procesar
from mercado_laboral.texto import extraer_habilidades


def ofertas(*filas):
    base = dict(fuente="x", empresa="Acme", lugar="Madrid", url="https://empresa.example/1", salario=None, descripcion="Python")
    return procesar(pd.DataFrame([{**base, **f} for f in filas]))


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(actualizar, "HISTORICO", tmp_path / "historico")
    monkeypatch.setattr(actualizar, "DATOS_PANEL", tmp_path / "docs" / "datos.json")
    return tmp_path


DIA = ofertas(
    dict(titulo="AI Engineer", descripcion="Python, AI agents, guardrails. Salario: 40.000 - 50.000 €"),
    dict(titulo="Data Engineer", descripcion="SQL y Spark"),
    dict(titulo="Junior Data Analyst", descripcion="Sin nada reconocible"),
)


def test_porcentajes_sobre_las_ofertas_con_alguna_habilidad():
    tabla = actualizar.habilidades_del_dia(DIA, "2027-01-02")
    total = tabla[tabla.puesto == actualizar.TOTAL].set_index("habilidad")
    assert total.base.unique().tolist() == [2]
    assert total.pct["Python"] == 50 and total.ofertas["SQL"] == 1


def test_una_oferta_repetida_otro_dia_no_se_cuenta_dos_veces():
    vacio = pd.DataFrame(columns=actualizar.COLUMNAS_OFERTA)
    primero = actualizar.acumular(vacio, DIA, "2027-01-02")
    nueva = ofertas(dict(titulo="AI Engineer", empresa="ACME"), dict(titulo="Data Scientist"))
    junto = actualizar.acumular(primero, nueva, "2027-01-03").set_index("puesto")
    assert len(junto) == 4
    assert junto.loc["Ingeniero de ML / IA", ["primera_vez", "ultima_vez"]].tolist() == ["2027-01-02", "2027-01-03"]
    assert junto.loc["Data Engineer", "ultima_vez"] == "2027-01-02"


def test_repetir_el_dia_lo_sustituye(carpeta):
    for _ in range(2):
        actualizar.guardar_dia(DIA, 100, "2027-01-02")
    assert len(pd.read_csv(carpeta / "historico/diario.csv")) == 1
    assert len(pd.read_csv(carpeta / "historico/ofertas.csv")) == 3
    assert not pd.read_csv(carpeta / "historico/habilidades.csv").duplicated(["fecha", "puesto", "habilidad"]).any()


def test_el_historico_no_publica_empresa_titulo_ni_enlace(carpeta):
    actualizar.guardar_dia(DIA, 100, "2027-01-02")
    texto = "".join(r.read_text("utf-8") for r in (carpeta / "historico").iterdir()).lower()
    assert "acme" not in texto and "https" not in texto and "junior data analyst" not in texto


@pytest.mark.parametrize("hoy, fallos, aceptado", [(200, 0, True), (110, 3, True), (90, 0, False), (0, 0, False), (200, 50, False)])
def test_un_dia_raro_no_entra_en_el_historico(hoy, fallos, aceptado):
    anteriores = pd.DataFrame(dict(fecha=["a", "b", "c"], ofertas=[200, 210, 190]))
    assert (actualizar.revisar(hoy, fallos, 64, anteriores) is None) is aceptado


def test_datos_del_panel(carpeta, monkeypatch):
    monkeypatch.setattr(actualizar, "MIN_BASE", 1)
    actualizar.guardar_dia(DIA, 100, "2027-01-02")
    actualizar.guardar_dia(DIA, 120, "2027-01-03")
    actualizar.escribir_panel()
    datos = json.loads((carpeta / "docs/datos.json").read_text("utf-8"))
    assert datos["fecha"] == "2027-01-03" and datos["dias"] == 2 and datos["hoy"]["leidas"] == 120
    assert datos["salarios"] == dict(ofertas=1, mediana=45000)
    assert datos["agentes"] == dict(ofertas=1, seguridad=1)
    assert datos["evolucion"]["Ingeniero de ML / IA"]["Agentes de IA"] == [["2027-01-02", 100.0], ["2027-01-03", 100.0]]


@pytest.mark.parametrize("texto, tema, esta", [
    ("You will design guardrails and defend against prompt injection", "Seguridad de IA", True),
    ("Experience in AI safety", "Seguridad de IA", True),
    ("Seguro médico y seguridad en el trabajo", "Seguridad de IA", False),
    ("Cloud security and data security", "Seguridad de IA", False),
    ("Build LLM evaluation pipelines", "Evaluación de IA", True),
    ("Annual performance evaluation", "Evaluación de IA", False),
])
def test_temas_de_ia(texto, tema, esta):
    assert (tema in extraer_habilidades(texto)) is esta
