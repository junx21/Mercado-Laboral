"""Recogida diaria: añade el día al histórico y prepara los datos del panel de docs/.

Uso: python -m mercado_laboral.actualizar            # recoge, revisa y guarda
     python -m mercado_laboral.actualizar --panel    # solo rehace docs/datos.json

El histórico no guarda el texto, la empresa ni el enlace de ninguna oferta: solo lo que se
extrajo de ella y un identificador para no contarla dos veces.
"""
import datetime as dt
import hashlib
import json
import re
import sys

import pandas as pd
import yaml

from .recoger import RAIZ, procesar, recoger

HISTORICO = RAIZ / "historico"
DATOS_PANEL = RAIZ / "docs" / "datos.json"
TOTAL = "Todas"
MIN_BASE = 10  # con menos ofertas, un porcentaje por puesto no dice nada
CAIDA_MAXIMA = 0.5
COLUMNAS_OFERTA = ["id", "primera_vez", "ultima_vez", "puesto", "nivel", "habilidades", "salario_min", "salario_max"]


def identificador(empresa, titulo):
    limpio = "|".join(re.sub(r"\W+", "", str(x).lower()) for x in (empresa, titulo))
    return hashlib.sha256(limpio.encode()).hexdigest()[:12]


def leer(nombre, columnas):
    ruta = HISTORICO / nombre
    return pd.read_csv(ruta) if ruta.exists() else pd.DataFrame(columns=columnas)


def resumen_del_dia(df, fecha, leidas):
    """Una fila con lo principal de las ofertas dirigidas a España."""
    medio = ((df.salario_min + df.salario_max) / 2).dropna()
    return dict(fecha=fecha, leidas=leidas, ofertas=len(df), empresas=df.empresa.nunique(),
                junior=int((df.nivel == "Prácticas / Junior").sum()), con_salario=len(medio),
                salario_mediano=int(medio.median()) if len(medio) else None)


def habilidades_del_dia(df, fecha):
    """% de ofertas que piden cada habilidad, sobre las que mencionan al menos una."""
    con_datos = df[df.habilidades.str.len() > 0]
    filas = []
    for grupo, parte in [(TOTAL, con_datos), *con_datos.groupby("puesto")]:
        cuenta = parte.habilidades.explode().value_counts()
        filas += [dict(fecha=fecha, puesto=grupo, habilidad=h, ofertas=int(n), base=len(parte), pct=round(n / len(parte) * 100, 1)) for h, n in cuenta.items()]
    return pd.DataFrame(filas, columns=["fecha", "puesto", "habilidad", "ofertas", "base", "pct"])


def acumular(previas, df, fecha):
    """Suma las ofertas nuevas y actualiza cuándo se vio por última vez cada una."""
    hoy = pd.DataFrame(dict(
        id=[identificador(e, t) for e, t in zip(df.empresa, df.titulo)], primera_vez=fecha, ultima_vez=fecha,
        puesto=df.puesto.tolist(), nivel=df.nivel.tolist(), habilidades=["|".join(h) for h in df.habilidades],
        salario_min=df.salario_min.tolist(), salario_max=df.salario_max.tolist()), columns=COLUMNAS_OFERTA).drop_duplicates("id")
    if previas.empty:
        return hoy.sort_values("id", ignore_index=True)
    vistas = previas.set_index("id").primera_vez
    hoy["primera_vez"] = hoy.id.map(vistas).fillna(hoy.primera_vez)
    antiguas = previas[~previas.id.isin(hoy.id)]
    return pd.concat([antiguas, hoy]).sort_values(["primera_vez", "id"], ignore_index=True)


def revisar(ofertas, fallos, fuentes, anteriores):
    """Motivo para no guardar el día, o None. Un día malo no debe parecer una caída del mercado."""
    if fallos > fuentes / 2:
        return f"han fallado {fallos} de {fuentes} fuentes"
    referencia = anteriores.ofertas.tail(5).median() if len(anteriores) else 0
    if ofertas < referencia * CAIDA_MAXIMA:
        return f"solo hay {ofertas} ofertas y lo habitual son {referencia:.0f}"
    return None if ofertas else "no hay ninguna oferta"


def sin_dia(tabla, fecha):
    """Repetir la recogida el mismo día sustituye sus datos, no los duplica."""
    return tabla[tabla.fecha != fecha]


def datos_panel(diario, habilidades, ofertas):
    ultimo = diario.sort_values("fecha").iloc[-1]
    hoy = habilidades[habilidades.fecha == ultimo.fecha]
    puestos = {}
    for puesto, grupo in hoy.groupby("puesto"):
        base = int(grupo.base.iloc[0])
        if base >= MIN_BASE:
            grupo = grupo.sort_values(["pct", "habilidad"], ascending=[False, True])
            puestos[puesto] = dict(base=base, habilidades=[[h, p, int(n)] for h, p, n in zip(grupo.habilidad, grupo.pct, grupo.ofertas)])
    evolucion = {}
    for (puesto, habilidad), g in habilidades.sort_values("fecha").groupby(["puesto", "habilidad"]):
        if puesto in puestos:
            evolucion.setdefault(puesto, {})[habilidad] = [[f, p] for f, p in zip(g.fecha, g.pct)]
    # Las ofertas acumuladas dan más muestra; si aún no hay, sirve la cifra del último día.
    medio = ((ofertas.salario_min + ofertas.salario_max) / 2).dropna() if len(ofertas) else []
    salarios = None
    if len(medio) >= MIN_BASE:
        salarios = dict(ofertas=len(medio), mediana=int(medio.median()))
    elif ultimo.con_salario >= MIN_BASE:
        salarios = dict(ofertas=int(ultimo.con_salario), mediana=int(ultimo.salario_mediano))
    agentes = None
    if len(ofertas):
        listas = ofertas.habilidades.fillna("").str.split("|")
        piden = listas[listas.map(lambda x: "Agentes de IA" in x)]
        if len(piden) >= MIN_BASE:
            agentes = dict(ofertas=len(piden), seguridad=int(piden.map(lambda x: "Seguridad de IA" in x).sum()))
    return dict(
        fecha=ultimo.fecha, dias=int(diario.fecha.nunique()), acumuladas=len(ofertas),
        hoy={k: int(ultimo[k]) for k in ("leidas", "ofertas", "empresas", "junior", "con_salario")},
        salarios=salarios, agentes=agentes, puestos=puestos, evolucion=evolucion)


def escribir_panel():
    diario, habilidades = leer("diario.csv", []), leer("habilidades.csv", [])
    datos = datos_panel(diario, habilidades, leer("ofertas.csv", COLUMNAS_OFERTA))
    DATOS_PANEL.parent.mkdir(exist_ok=True)
    DATOS_PANEL.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def guardar_dia(df, leidas, fecha):
    HISTORICO.mkdir(exist_ok=True)
    resumen = pd.DataFrame([resumen_del_dia(df, fecha, leidas)])
    tablas = {"diario.csv": resumen, "habilidades.csv": habilidades_del_dia(df, fecha)}
    for nombre, nuevas in tablas.items():
        previas = leer(nombre, nuevas.columns)
        junto = nuevas if previas.empty else pd.concat([sin_dia(previas, fecha), nuevas])
        junto.to_csv(HISTORICO / nombre, index=False, lineterminator="\n")
    acumular(leer("ofertas.csv", COLUMNAS_OFERTA), df, fecha).to_csv(HISTORICO / "ofertas.csv", index=False, lineterminator="\n")


def main(argumentos=None):
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if "--panel" not in argumentos:
        config = yaml.safe_load((RAIZ / "config/fuentes.yaml").read_text(encoding="utf-8"))
        bruto, errores = recoger(config)
        for e in errores:
            print("AVISO", e)
        fuentes = sum(len(v) for v in config.values()) + 3  # Jobicy, Remotive y Arbeitnow no llevan parámetro
        df = procesar(bruto) if len(bruto) else pd.DataFrame(columns=["ambito"])
        df = df[df.ambito == "España"].reset_index(drop=True)
        fecha = f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d}"
        motivo = revisar(len(df), len(errores), fuentes, sin_dia(leer("diario.csv", ["fecha", "ofertas"]), fecha))
        if motivo:
            raise SystemExit(f"No guardo el {fecha}: {motivo}")
        guardar_dia(df, len(bruto), fecha)
        print(f"{fecha}: {len(bruto)} ofertas leídas, {len(df)} de datos dirigidas a España")
    escribir_panel()


if __name__ == "__main__":
    main()
