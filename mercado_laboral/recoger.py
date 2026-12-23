"""Recoge ofertas de datos abiertas en España desde APIs públicas.

Uso: python -m mercado_laboral.recoger
"""
import datetime as dt
import pathlib
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import yaml

from .texto import clasificar_nivel, clasificar_puesto, extraer_habilidades, extraer_salario, limpiar_html

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ESPANA = re.compile(r"spain|españa|madrid|barcelona|valencia|m[aá]laga|sevill[ae]|bilbao|zaragoza|alicante", re.I)
# Una oferta abierta a más países que estos es remota europea o mundial, no del mercado español.
MAX_LUGARES = 5
CABECERAS = {"User-Agent": "mercado-laboral-datos/1.0"}


def pedir(url, **parametros):
    for intento in range(3):
        r = requests.get(url, params=parametros, headers=CABECERAS, timeout=40)
        if r.status_code != 429:
            break
        time.sleep(int(r.headers.get("Retry-After", 5 * (intento + 1))))
    r.raise_for_status()
    return r.json()


def oferta(fuente, empresa, titulo, lugar, url, descripcion, salario=None):
    return dict(fuente=fuente, empresa=empresa, titulo=titulo.strip(), lugar=lugar or "", url=url,
                descripcion=limpiar_html(descripcion), salario=salario)


def rango_eur(minimo, maximo, moneda, periodo):
    anual = str(periodo or "").lower() in {"annual", "yearly", "year", "1 year", "per-year-salary"}
    if minimo and maximo and moneda == "EUR" and anual:
        return minimo, maximo
    return None


def greenhouse(empresa):
    for j in pedir(f"https://boards-api.greenhouse.io/v1/boards/{empresa}/jobs", content="true")["jobs"]:
        yield oferta("Greenhouse", empresa, j["title"], (j.get("location") or {}).get("name"), j["absolute_url"], j.get("content"))


def lever(empresa):
    for j in pedir(f"https://api.lever.co/v0/postings/{empresa}", mode="json"):
        cat = j.get("categories") or {}
        lugar = "; ".join(cat.get("allLocations") or [cat.get("location") or ""])
        texto = " ".join([j.get("descriptionPlain") or "", *(x.get("content", "") for x in j.get("lists", [])), j.get("additionalPlain") or ""])
        s = j.get("salaryRange") or {}
        yield oferta("Lever", empresa, j["text"], lugar, j["hostedUrl"], texto,
                     rango_eur(s.get("min"), s.get("max"), s.get("currency"), s.get("interval")))


def ashby(empresa):
    for j in pedir(f"https://api.ashbyhq.com/posting-api/job-board/{empresa}", includeCompensation="true")["jobs"]:
        lugares = [j.get("location") or ""] + [x.get("location") or "" for x in j.get("secondaryLocations") or []]
        pais = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        salario = None
        for c in (j.get("compensation") or {}).get("summaryComponents") or []:
            if c.get("compensationType") == "Salary":
                salario = salario or rango_eur(c.get("minValue"), c.get("maxValue"), c.get("currencyCode"), c.get("interval"))
        yield oferta("Ashby", empresa, j["title"], "; ".join([*lugares, pais]), j["jobUrl"], j.get("descriptionHtml"), salario)


def smartrecruiters(empresa):
    base, desde = f"https://api.smartrecruiters.com/v1/companies/{empresa}/postings", 0
    while True:
        pagina = pedir(base, country="es", limit=100, offset=desde)
        for j in pagina["content"]:
            if not clasificar_puesto(j["name"]):
                continue  # el texto completo exige una petición por oferta
            d = pedir(f"{base}/{j['id']}")
            secciones = ((d.get("jobAd") or {}).get("sections") or {}).values()
            yield oferta("SmartRecruiters", empresa, j["name"], f"{j['location'].get('city')}, Spain",
                         d.get("postingUrl") or d.get("ref"), " ".join(s.get("text") or "" for s in secciones))
        desde += 100
        if desde >= pagina["totalFound"]:
            return


def himalayas(busqueda, paginas=5):
    for n in range(1, paginas + 1):
        d = pedir("https://himalayas.app/jobs/api/search", q=busqueda, country="ES", exclude_worldwide="true", page=n)
        for j in d["jobs"]:
            yield oferta("Himalayas", j["companyName"], j["title"], "; ".join(j.get("locationRestrictions") or []), j["guid"],
                         j.get("description"), rango_eur(j.get("minSalary"), j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod")))
        if n * d["limit"] >= d["totalCount"]:
            return


def jobicy(_):
    for j in pedir("https://jobicy.com/api/jobs", geo="spain", count=200)["jobs"]:
        yield oferta("Jobicy", j["companyName"], j["jobTitle"], j.get("jobGeo"), j["url"], j.get("jobDescription"),
                     rango_eur(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency"), j.get("salaryPeriod")))


def remotive(_):
    for j in pedir("https://remotive.com/api/remote-jobs", category="data")["jobs"]:
        yield oferta("Remotive", j["company_name"], j["title"], j.get("candidate_required_location"), j["url"], j.get("description"))


def arbeitnow(_, paginas=5):
    for n in range(1, paginas + 1):
        for j in pedir("https://www.arbeitnow.com/api/job-board-api", page=n)["data"]:
            yield oferta("Arbeitnow", j["company_name"], j["title"], j.get("location"), j["url"], j.get("description"))


def recoger(config):
    tareas = [(f, e) for f in (greenhouse, lever, ashby, smartrecruiters) for e in config[f.__name__]]
    tareas += [(himalayas, b) for b in config["busquedas"]] + [(f, None) for f in (jobicy, remotive, arbeitnow)]

    def ejecutar(tarea):
        fuente, argumento = tarea
        try:
            return list(fuente(argumento)), None
        except (requests.RequestException, KeyError, ValueError) as e:
            return [], f"{fuente.__name__}/{argumento}: {type(e).__name__} {e}"

    filas, errores = [], []
    with ThreadPoolExecutor(6) as grupo:
        for ofertas, error in grupo.map(ejecutar, tareas):
            filas += ofertas
            if error:
                errores.append(error)
    return pd.DataFrame(filas), errores


def procesar(df):
    """Filtra puestos de datos en España, quita repetidos y extrae habilidades y salario."""
    df = df.assign(puesto=df.titulo.map(clasificar_puesto))
    df = df[df.puesto.notna() & df.lugar.str.contains(ESPANA)].copy()
    df["ambito"] = ["España" if len({x.strip() for x in lugar.split(";") if x.strip()}) <= MAX_LUGARES else "Remoto internacional" for lugar in df.lugar]
    df["nivel"] = df.titulo.map(clasificar_nivel)
    clave = df.empresa.str.lower().str.replace(r"\W", "", regex=True) + "|" + df.titulo.str.lower().str.replace(r"\W+", " ", regex=True)
    df = df[~clave.duplicated()].copy()
    df["habilidades"] = df.descripcion.map(extraer_habilidades)
    salarios = [s if isinstance(s, tuple) else extraer_salario(t) for s, t in zip(df.salario, df.descripcion)]
    df["salario_min"] = [s[0] if s else None for s in salarios]
    df["salario_max"] = [s[1] if s else None for s in salarios]
    return df.drop(columns="salario").reset_index(drop=True)


def main():
    config = yaml.safe_load((RAIZ / "config/fuentes.yaml").read_text(encoding="utf-8"))
    bruto, errores = recoger(config)
    df = procesar(bruto)
    destino = RAIZ / "datos" / f"ofertas_{dt.date.today():%Y-%m-%d}.json"
    destino.parent.mkdir(exist_ok=True)
    df.to_json(destino, orient="records", force_ascii=False, indent=1)
    print(f"{len(bruto)} ofertas leídas, {len(df)} de datos accesibles desde España, {(df.ambito == 'España').sum()} dirigidas a España, {int(df.salario_min.notna().sum())} con salario publicado")
    print(df.fuente.value_counts().to_string())
    for e in errores:
        print("AVISO", e)


if __name__ == "__main__":
    main()
