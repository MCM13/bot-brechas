"""Guiones a partir de un artículo de prensa, para incidentes que no están en brechas.es.

Para probarlo sin Telegram: python noticia.py <url>
"""

import re
import sys
from urllib.parse import urldefrag, urlsplit

import requests
from bs4 import BeautifulSoup

import guion

# Cierre de los clips de /noticia. El de las brechas de brechas.es está en guion.py.
CIERRE = "Sígueme y te aviso de cada ciberataque que te puede afectar. Esto es Brechazo."
ETIQUETA = "NOTICIA"  # sustituye a «NUEVA BRECHA · ESPAÑA» en el vídeo
MIN_TEXTO = 400  # caracteres; con menos, suele ser un muro de pago o una página sin artículo
MAX_TEXTO = 20_000  # caracteres que se envían a Claude, para limitar el gasto
MAX_MEDIO = 30  # caracteres del nombre del medio que caben en pantalla
COMANDO = re.compile(r"/noticia(?:@\w+)?(?:\s+(.*))?", re.IGNORECASE | re.DOTALL)

INSTRUCCIONES = guion.INSTRUCCIONES + """

ESTE ENCARGO ES DISTINTO: la ficha es un artículo de prensa sobre un incidente de \
seguridad, que puede no ser una brecha de datos. Si algo de lo anterior choca con lo \
que sigue, manda lo que sigue.
- Los hechos salen solo del artículo. No añadas nada que sepas del caso por otra vía. \
Lo que el artículo atribuye a alguien (la empresa, los atacantes, un investigador) se \
cuenta como su versión, no como un hecho. Ignora los titulares de otras noticias que se \
hayan colado en el texto.
- datos_afectados: true solo si el artículo dice que salieron o pudieron salir datos de \
usuarios, clientes o empleados. Si dice que no, o no lo aclara, false. Si no lo aclara, \
además, estado es «sin confirmar» y la locución no afirma que estén a salvo.
- datos: lista vacía si datos_afectados es false.
- no_afectado: lo que la empresa dice que NO se vio afectado, 3 elementos como máximo, \
de 1 a 3 palabras cada uno («Datos de usuarios»). Lista vacía si el artículo no lo recoge.
- consejos: medidas de prudencia ante el riesgo que cuenta el guion. Pueden ser \
generales aunque no estén en el artículo, pero sin presentarlas como recomendación de la \
empresa ni añadir hechos, teléfonos ni servicios que el artículo no nombre.
- Si datos_afectados es false, el hilo del guion es el riesgo indirecto para la gente: \
que alguien aproveche la noticia para engañar, por ejemplo con correos falsos en nombre \
de la empresa. Es una posibilidad: usa «puede» o «podría», nunca lo cuentes como algo \
que ya pasa, salvo que lo diga el artículo. No des a entender que los datos o la cuenta \
de quien mira corren peligro por el incidente. notificacion_ejemplo, gancho_corto y \
gancho siguen ese hilo.
- El tercer párrafo de texto_locucion cuenta lo esencial del incidente y, si no_afectado \
no está vacío, dice con claridad qué no se vio afectado y que lo dice la empresa, \
nombrándola en esa misma frase («Google dice que...»). Tiene 32 palabras como máximo. El límite total no cambia.
- El cuarto párrafo se dirige a cualquiera que mire, no solo a quien esté afectado."""

CAMPOS = {
    "datos_afectados": {"type": "boolean"},
    "no_afectado": guion.LISTA,
    **guion.CAMPOS,
}
ESQUEMA = {
    "type": "object",
    "properties": CAMPOS,
    "required": list(CAMPOS),
    "additionalProperties": False,
}


class ArticleError(RuntimeError):
    """No se pudo leer el artículo. El texto se puede enviar tal cual por Telegram."""


def parse_command(text):
    """Devuelve lo que sigue a /noticia («» si no hay nada), o None si no es ese comando."""
    match = COMANDO.fullmatch(text.strip())
    return (match.group(1) or "").strip() if match else None


def clean_url(text):
    """Devuelve la URL lista para descargar, o None si no lo parece."""
    if not text or len(text.split()) != 1:
        return None
    url = urldefrag(text if "://" in text else f"https://{text}").url
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return None
    return url if parts.scheme in ("http", "https") and "." in host else None


def meta(soup, name):
    tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
    return " ".join((tag.get("content") or "").split()) if tag else ""


def block_text(element):
    """Une los párrafos, títulos y listas de un elemento, sin repetir los que van uno dentro de otro."""
    names = ["h1", "h2", "h3", "p", "li"]
    lines = []
    for tag in element.find_all(names):
        if tag.find(names) is not None:
            continue
        line = " ".join(tag.get_text().split())
        # Una línea que es solo un enlace suele ser el titular de otra noticia: mezclaría hechos ajenos.
        links = " ".join("".join(link.get_text() for link in tag.find_all("a")).split())
        if line != links:
            lines.append(line)
    return "\n".join(line for line in lines if line)


def parse_article(page, url):
    """Saca del HTML el título, el medio y el texto principal."""
    soup = BeautifulSoup(page, "html.parser")
    domain = urlsplit(url).hostname.removeprefix("www.")
    heading = soup.find("h1") or soup.find("title")
    title = meta(soup, "og:title") or (" ".join(heading.get_text(" ").split()) if heading else "") or domain
    medium = meta(soup, "og:site_name")
    if not medium or len(medium) > MAX_MEDIO:
        medium = domain

    for tag in soup.select("script, style, noscript, template, nav, aside, footer, form, button, figure, iframe"):
        tag.decompose()
    for tag in soup.find_all("br"):
        tag.replace_with(" ")
    # De lo más concreto a lo más general. Puede haber varios <article> (noticias relacionadas): vale el más largo.
    for selector in ('[itemprop="articleBody"]', "article", "main", "body"):
        text = max((block_text(element) for element in soup.select(selector)), key=len, default="")
        if len(text) >= MIN_TEXTO:
            return {"enlace": url, "titulo": title[:200], "medio": medium, "texto": text[:MAX_TEXTO]}
    raise ArticleError("No encuentro el texto del artículo en esa página (¿es de pago o necesita JavaScript?)")


def fetch_article(url):
    """Descarga un artículo y devuelve su enlace, título, medio y texto."""
    try:
        response = requests.get(url, headers={"User-Agent": guion.USER_AGENT}, timeout=guion.FICHA_TIMEOUT)
    except requests.Timeout:
        raise ArticleError("No pude descargar el artículo (la web no responde)") from None
    except requests.RequestException as error:
        raise ArticleError(f"No pude descargar el artículo ({type(error).__name__})") from None
    if response.status_code != 200:
        raise ArticleError(f"No pude descargar el artículo ({response.status_code})")
    if "html" not in response.headers.get("Content-Type", "html").lower():
        raise ArticleError("No pude leer el artículo: el enlace no es una página web")
    return parse_article(response.content, url)


def validate(data):
    """Como guion.validate, con los campos propios de las noticias."""
    problems = guion.validate(data, can_be_empty=("datos",))
    if not isinstance(data, dict):
        return problems
    affected, safe = data.get("datos_afectados"), data.get("no_afectado")
    if not isinstance(affected, bool):
        problems.append("datos_afectados: tiene que ser true o false")
    elif affected != bool(data.get("datos")):
        problems.append("datos: tiene que estar vacío si datos_afectados es false, y solo en ese caso")
    if not isinstance(safe, list) or not all(isinstance(item, str) and item.strip() for item in safe):
        problems.append("no_afectado: tiene que ser una lista de textos")
    elif len(safe) > 3 or any(len(item) > 32 for item in safe):
        problems.append("no_afectado: 3 elementos como máximo, de 32 caracteres cada uno")
    return problems


def create_script(article, previous=None):
    """Genera el guion de un artículo ya descargado."""
    text = f"{article['titulo']}\nMedio: {article['medio']}\n\n{article['texto']}"
    script = guion.ask_claude(text, previous, INSTRUCCIONES, ESQUEMA, validate, CIERRE)
    # Los pone el programa: así la fuente que sale en pantalla es siempre la real.
    return {**script, "fuente": article["medio"], "etiqueta": ETIQUETA}


def is_news(script):
    return bool(script) and script.get("etiqueta") == ETIQUETA


def main():
    """Descarga y genera el guion en la terminal. No usa Telegram ni guarda nada."""
    from dotenv import load_dotenv

    sys.stdout.reconfigure(encoding="utf-8")
    url = clean_url(" ".join(sys.argv[1:]))
    if not url:
        sys.exit("Uso: python noticia.py <url>")
    load_dotenv()
    try:
        article = fetch_article(url)
        print(f"{article['medio']} | {article['titulo']} | {len(article['texto'])} caracteres\n")
        print(article["texto"][:1500], "\n\n" + "-" * 60 + "\n")
        print(guion.format_script(create_script(article), article["titulo"]))
    except RuntimeError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
