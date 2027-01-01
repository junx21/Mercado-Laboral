"""Clasificación de puestos y extracción de habilidades y salarios del texto de una oferta."""
import html
import re

# El orden importa: gana la primera regla que encaja.
ROLES = [
    ("Analytics Engineer", r"analytics engineer"),
    ("Ingeniero de ML / IA", r"(machine learning|\bml\b|\bmlops\b|\bai\b|\bia\b|\bllm\b|gen ?ai|deep learning|\bnlp\b|computer vision).{0,25}(engineer|ingenier|developer|desarrollador)|(engineer|ingenier\S*|developer|desarrollador\S*).{0,25}(machine learning|\bml\b|\bai\b|\bia\b|\bllm\b|gen ?ai|inteligencia artificial)"),
    ("Data Engineer", r"data engineer|ingenier\S* de datos|big data|data platform engineer|data architect|arquitect\S* de datos|\betl\b|databricks (engineer|developer)"),
    ("Data Scientist", r"data scien|cient[ií]fic\S* de datos|applied scientist|machine learning scientist"),
    ("Data Analyst / BI", r"data analy|analista de datos|business intelligence|\bbi\b|product analyst|analytics (analyst|manager|consultant)|power bi"),
]
_ROLES = [(nombre, re.compile(patron, re.I)) for nombre, patron in ROLES]
_NO_DATOS = re.compile(r"data cent(er|re)|data entry|data protection|protecci[oó]n de datos|designer|sales|account (executive|manager)|recruit|\bcounsel\b|\baudit\b|ai trainer|ai evaluation|ai specialist|value engineer", re.I)

HABILIDADES = {
    "Python": r"python", "SQL": r"sql", "R": r"(?-i:R)(?!&)", "Scala": r"scala", "Java": r"java",
    "AWS": r"aws|amazon web services", "Azure": r"azure", "GCP": r"gcp|google cloud(?: platform)?",
    "Spark": r"(?:py)?spark", "Databricks": r"databricks", "Snowflake": r"snowflake",
    "BigQuery": r"big ?query", "Redshift": r"redshift", "Airflow": r"airflow", "dbt": r"dbt",
    "Kafka": r"kafka", "Hadoop": r"hadoop", "NoSQL": r"no ?sql|mongodb|cassandra",
    "Power BI": r"power ?bi", "Tableau": r"tableau", "Looker": r"looker", "Qlik": r"qlik(?:view|sense)?", "Excel": r"excel(?! (?:in|at|as|en)\b)(?<!to excel)(?<!you excel)",
    "Docker": r"docker", "Kubernetes": r"kubernetes|k8s", "Terraform": r"terraform",
    "Git": r"git|github|gitlab", "CI/CD": r"ci ?/ ?cd",
    "pandas": r"pandas", "scikit-learn": r"scikit[- ]learn|sklearn", "TensorFlow": r"tensorflow", "PyTorch": r"pytorch",
    "MLflow": r"mlflow", "LLM": r"llms?|large language models?", "IA generativa": r"gen(?:erative)?[- ]?ai|ia generativa|inteligencia artificial generativa",
    "RAG": r"(?-i:RAG)|retrieval[- ]augmented generation", "LangChain": r"lang(?:chain|graph)", "Agentes de IA": r"ai agents?|agentic|agentes? de ia",
    "Evaluación de IA": r"(?:llm|ai|agent|model|rag) evals?|(?:llm|ai|agent|rag) evaluations?|evals|evaluaci[oó]n de (?:llms?|agentes|ia)",
    "Seguridad de IA": r"prompt injections?|guard ?rails?|jailbreak\w*|(?:ai|llm|agent|model) (?:security|safety|red[- ]team\w*)|seguridad (?:de|en) (?:la )?ia",
    "Inglés": r"english|ingl[eé]s",
}
_HABILIDADES = {k: re.compile(rf"(?<![\w+#])(?:{v})(?![\w+#])", re.I) for k, v in HABILIDADES.items()}

_NUM = r"\d{1,3}(?:[.,\s]\d{3})+|\d{2,3}\s?k|\d{5,6}"
_RANGO = re.compile(rf"(?P<m1>€|eur(?:os?)?)?\s*(?P<a>{_NUM})\s*(?P<m2>€|eur(?:os?)?)?\s*(?:-|–|—|a|to|y|and|hasta)\s*(?P<m3>€|eur(?:os?)?)?\s*(?P<b>{_NUM})\s*(?P<m4>€|eur(?:os?)?)?", re.I)
MIN_ANUAL, MAX_ANUAL = 12_000, 300_000


def limpiar_html(texto):
    texto = html.unescape(html.unescape(texto or ""))
    texto = re.sub(r"<(script|style).*?</\1>", " ", texto, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", texto)).strip()


def clasificar_puesto(titulo):
    """Devuelve la familia de puesto, o None si la oferta no es de datos."""
    if _NO_DATOS.search(titulo):
        return None
    return next((nombre for nombre, patron in _ROLES if patron.search(titulo)), None)


NIVELES = [
    ("Prácticas / Junior", re.compile(r"\b(junior|jr|intern|internship|becari\w*|pr[aá]cticas|trainee|graduate)\b", re.I)),
    ("Senior o superior", re.compile(r"\b(senior|sr|s[eé]nior|staff|lead|principal|head|manager|director|experto)\b", re.I)),
]


def clasificar_nivel(titulo):
    return next((nombre for nombre, patron in NIVELES if patron.search(titulo)), "Sin indicar")


def extraer_habilidades(texto):
    return [nombre for nombre, patron in _HABILIDADES.items() if patron.search(texto)]


def _a_numero(texto):
    texto = texto.lower().strip()
    if texto.endswith("k"):
        return int(texto[:-1]) * 1000
    return int(re.sub(r"\D", "", texto))


def extraer_salario(texto):
    """Devuelve (mínimo, máximo) anual en euros si la oferta lo publica, o None.

    Solo acepta rangos con la moneda escrita; no estima ni convierte otras monedas.
    """
    for m in _RANGO.finditer(texto):
        if not any(m[g] for g in ("m1", "m2", "m3", "m4")):
            continue
        a, b = _a_numero(m["a"]), _a_numero(m["b"])
        if MIN_ANUAL <= a <= b <= MAX_ANUAL and b <= 3 * a:
            return a, b
    return None
