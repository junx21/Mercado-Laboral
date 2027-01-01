# Mercado laboral de datos en España

Qué piden y cuánto pagan las ofertas de datos e IA en España, a partir de ofertas reales recogidas cada día de APIs públicas.

**[Ver el panel](https://junx21.github.io/Mercado-Laboral/)**

## Resultados (23 de diciembre de 2026)

De 10.403 ofertas leídas, 214 son de datos o IA y van dirigidas a España, de 93 empresas.

- **Python (73 %) y SQL (57 %) son la base.** El inglés aparece en el 56 % de las ofertas.
- **La IA generativa ya es un requisito habitual.** El 53 % de las ofertas de ingeniería de ML / IA mencionan LLM, el 49 % agentes y el 43 % RAG.
- **Hay muy poca oferta explícitamente junior:** 6 de 214 títulos, frente a 86 que piden un perfil senior o superior. Los otros 122 no lo indican en el título.
- **Solo 45 ofertas (21 %) publican salario.** La mediana del centro del rango es de 51.200 € brutos al año.

![Habilidades más pedidas](resultados/habilidades_actual.png)

![Salarios publicados](resultados/salarios.png)

### Del dato al proyecto

34 de las 70 ofertas de ingeniería de ML e IA (49 %) mencionan agentes. Para practicarlo hice [inbox-agent](https://github.com/junx21/inbox-agent), un agente que ordena el correo, y lo ataqué con correos trampa para ver qué consigue alguien que logre engañar a la IA.

La recogida diaria también cuenta cuántas ofertas hablan de **evaluar** esos sistemas o de su **seguridad**. Son categorías nuevas, así que no hay cifra para el 23 de diciembre.

### Referencia histórica: 2023

19.607 ofertas únicas en España, publicadas en portales como BeBee (9.252), LinkedIn (4.648) e Indeed (687).

![Habilidades por puesto en 2023](resultados/habilidades_por_puesto_2023.png)

Las tablas completas están en [`resultados/`](resultados).

## Fuentes

| Fuente | Qué aporta | Acceso |
|---|---|---|
| Greenhouse, Lever, Ashby, SmartRecruiters | Ofertas de los portales de empleo de 60 empresas | API pública sin clave |
| [Himalayas](https://himalayas.app/api), [Jobicy](https://jobicy.com), [Remotive](https://remotive.com), [Arbeitnow](https://www.arbeitnow.com) | Agregadores, sobre todo de trabajo remoto | API pública sin clave |
| [data_jobs](https://huggingface.co/datasets/lukebarousse/data_jobs), de Luke Barousse | Histórico de 2023, con ofertas de LinkedIn e Indeed | Apache 2.0 |

No se hace scraping de LinkedIn, Indeed ni Glassdoor. Las dos primeras están representadas a través del histórico.
Las ofertas en bruto no se publican en este repositorio, solo resultados agregados y los salarios que cada empresa anuncia.

## Cómo funciona

1. `recoger.py` consulta las fuentes, se queda con los puestos de datos en España y quita repetidos.
2. `texto.py` clasifica el puesto y el nivel, y extrae habilidades y rangos salariales del texto en español o inglés.
3. `analizar.py` genera las tablas y los gráficos de esta página.
4. `actualizar.py` se ejecuta cada mañana con [GitHub Actions](.github/workflows/diario.yml): recoge, añade el día a [`historico/`](historico) y actualiza el [panel](docs).

Para que el histórico sea fiable:

- **Un día raro no se guarda.** Si fallan más de la mitad de las fuentes, o hay menos de la mitad de ofertas de lo habitual, el proceso se para y avisa. Así un error de conexión no parece una caída del mercado.
- **Cada oferta cuenta una vez**, aunque siga publicada semanas. Se guarda el primer y el último día que se vio.
- **No se publica la empresa, el título ni el enlace**: solo el puesto, las habilidades, el salario y un identificador.

```bash
pip install -r requirements.txt
python -m mercado_laboral.recoger    # guarda las ofertas de hoy en datos/
python -m mercado_laboral.analizar   # la primera vez descarga el histórico (231 MB)
python -m mercado_laboral.actualizar # lo mismo que hace GitHub cada mañana
python -m http.server -d docs        # el panel, en http://localhost:8000
python -m pytest
```

Para añadir empresas o búsquedas basta con editar [`config/fuentes.yaml`](config/fuentes.yaml).

## Limitaciones

- **La muestra actual no representa a todo el mercado.** 148 de las 214 ofertas vienen de Himalayas, centrado en trabajo remoto, y las empresas de los portales se eligieron a mano.
- **2023 y 2026 no se comparan directamente**, porque cambian las fuentes y el método de extracción de habilidades.
- **Los salarios de 2023 se descartan.** De las 101 ofertas únicas que lo traen, 94 proceden de un solo portal y muchas repiten cifras idénticas, lo que sugiere que son estimaciones.
- **No hay todavía un modelo que prediga salarios:** 45 ofertas son pocas para entrenarlo y evaluarlo con garantías. La recogida diaria sirve para ir juntando más.
- **El primer día del histórico (23 de diciembre) se reconstruyó** a partir de los porcentajes ya publicados, así que no tiene las ofertas una a una.
- Algunas ofertas dan una sola cifra ("desde" o "hasta"), que se toma como mínimo y máximo.
