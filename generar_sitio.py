#!/usr/bin/env python3
"""
generar_sitio.py — Genera el sitio COMPLETO (español e inglés) en una sola
carpeta lista para publicar, a partir de plantillas/, i18n/ y Data/.

    python generar_sitio.py              # genera y valida
    python generar_sitio.py --sin-validar
    python generar_sitio.py --csp        # fuerza la Content-Security-Policy en local

Resultado (carpeta definida en configuracion.py → CARPETA_SALIDA):

    Dr_STONE_FanWEB/
        index.html                        →  /
        Anime/index.html                  →  /Anime/
        Anime/season1/index.html          →  /Anime/season1/
        Anime/episodios/ep-01-01/index.html
        Manga/index.html, Manga/arcos/ …  →  /Manga/, /Manga/arcos/ …
        Personajes/ Ciencia/ Calificaciones/ Timeline/   ("Próximamente")
        en/ …                             →  la misma estructura en inglés
        assets/  Data/                    →  copia de tus carpetas del proyecto
        sitemap.xml  robots.txt  .nojekyll

"""

# region 0. IMPORTACIONES
import base64
import copy
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

try:
    from PIL import Image
except ImportError:  # Pillow es opcional: sin él no se escriben width/height
    Image = None
# endregion


# region 1. CONFIGURACIÓN
# ajustes personales viven en configuracion.py (SITE_URL, CONTACTO, CARPETA_SALIDA).
try:
    import configuracion as _cfg
except ImportError:  # el archivo es opcional
    _cfg = None

# URL pública sin barra final. La variable de entorno SITE_URL (GitHub Actions) tiene prioridad.
SITE_URL = (os.environ.get("SITE_URL") or getattr(_cfg, "SITE_URL", "") or "").rstrip("/")

# Correo o URL para que un titular de derechos pida retirar contenido.
CONTACTO = getattr(_cfg, "CONTACTO", "") or ""

# Carpeta del proyecto donde se genera el sitio completo.
CARPETA_SALIDA = getattr(_cfg, "CARPETA_SALIDA", "") or "Dr_STONE_FanWEB"

# Content-Security-Policy: se incluye al generar para publicar (SITE_URL definida)
# o al forzarla con --csp. En local queda desactivada para no romper la recarga
# automática de Live Server, que inyecta su propio script en las páginas.
CSP_ACTIVA = bool(SITE_URL) or "--csp" in sys.argv

# Imagen por defecto al compartir el sitio en redes (Open Graph / Twitter), 1200×630.
# Ruta relativa a la raíz del sitio o URL https. Se usa solo si SITE_URL está definida
# y el archivo existe (los crawlers de redes necesitan una URL absoluta).
OG_IMAGEN = "assets/img/og-default.jpg"

IDIOMAS = ["es", "en"]     # para agregar uno: crea i18n/<codigo>.json y añádelo aquí
IDIOMA_DEFECTO = "es"      # el que vive en la raíz del sitio

# Páginas del sitio. Se escriben SIEMPRE como "carpeta/index.html", relativas a la
# raíz del idioma; el generador calcula todos los enlaces a partir de estas rutas.
RUTA_INICIO = "index.html"
RUTA_ANIME = "Anime/index.html"
RUTA_MANGA = "Manga/index.html"
RUTAS_MANGA_SUB = {k: f"Manga/{k}/index.html" for k in ("arcos", "capitulos", "volumenes")}

# Secciones que aún no existen: se generan como "Próximamente".
SECCIONES_PROXIMAMENTE = {
    "personajes": "Personajes/index.html",
    "ciencia": "Ciencia/index.html",
    "calificaciones": "Calificaciones/index.html",
    "timeline": "Timeline/index.html",
}
ORDEN_NAV = ["anime", "manga", "personajes", "ciencia", "calificaciones", "timeline"]

RAIZ = Path(__file__).parent
SALIDA = RAIZ / CARPETA_SALIDA
MARCA_SALIDA = SALIDA / ".generado-por-generar_sitio"
MANIFIESTO_ANTIGUO = RAIZ / ".generado.txt"   # de versiones anteriores del generador
CARPETAS_PROPIAS = {"assets", "Data", "i18n", "plantillas", ".git", ".github", ".vscode"}

ENV = Environment(
    loader=FileSystemLoader(RAIZ / "plantillas"),
    autoescape=select_autoescape(["html", "jinja"]),
    trim_blocks=True,
    lstrip_blocks=True,
)
# endregion


# region 2. UTILIDADES
def es_url(valor) -> bool:
    return bool(re.match(r"https?://", valor or ""))


ENV.filters["src"] = lambda ruta, raiz: ruta if es_url(ruta) else f"{raiz}{ruta}"


def cargar_json(ruta: Path):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def clave_natural(texto: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", texto)]


def formato_numero(n) -> str:
    """1 -> '1' | 2.5 -> '2.5'"""
    return str(int(n)) if float(n).is_integer() else str(n)


def prefijo_temporada(n) -> str:
    return f"s{formato_numero(n)}"


# Rutas lógicas de cada tipo de página (relativas a la raíz del idioma)
def pag_temporada(n) -> str:
    return f"Anime/season{formato_numero(n)}/index.html"


def pag_episodio(ep_id: str) -> str:
    return f"Anime/episodios/{ep_id}/index.html"


_cache_dim: dict[str, tuple[int, int] | None] = {}


def dimensiones(ruta_rel: str):
    """(ancho, alto) de una imagen del proyecto, o None si no existe."""
    if ruta_rel in _cache_dim:
        return _cache_dim[ruta_rel]
    ruta = RAIZ / ruta_rel
    res = None
    if ruta.is_file():
        res = (0, 0)
        if Image is not None:
            try:
                with Image.open(ruta) as im:
                    res = im.size
            except Exception:  # noqa: BLE001
                res = (0, 0)
    _cache_dim[ruta_rel] = res
    return res


def posters_temporada(temp: dict) -> list[dict]:
    """Posters de una temporada, por orden de prioridad:
       1) la lista "posters" de la temporada en Data/episodios.json
          (rutas relativas a la raíz del sitio o URLs https);
       2) los archivos de assets/img/anime/s{N}_img_covers/ (sin duplicar
          .jpg/.webp con el mismo nombre; se prefiere .webp)."""
    explicitos = temp.get("posters") or []
    if explicitos:
        salida = []
        for ruta in explicitos:
            if es_url(ruta):
                salida.append({"src": ruta, "ancho": 2, "alto": 3})
                continue
            rel = ruta.lstrip("/")
            dim = dimensiones(rel)
            if dim:
                salida.append({"src": quote(rel, safe="/()._-~"), "ancho": dim[0] or 2, "alto": dim[1] or 3})
        return salida

    carpeta_rel = f"assets/img/anime/{prefijo_temporada(temp['numero'])}_img_covers"
    carpeta = RAIZ / carpeta_rel
    if not carpeta.is_dir():
        return []
    por_nombre: dict[str, Path] = {}
    for f in carpeta.iterdir():
        if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            previo = por_nombre.get(f.stem)
            if previo is None or f.suffix.lower() == ".webp":
                por_nombre[f.stem] = f
    salida = []
    for stem in sorted(por_nombre, key=clave_natural):
        rel = f"{carpeta_rel}/{por_nombre[stem].name}"
        ancho, alto = dimensiones(rel) or (0, 0)
        salida.append({"src": quote(rel, safe="/()._-~"), "ancho": ancho or 2, "alto": alto or 3})
    return salida


def fecha_larga(iso: str, t: dict) -> str:
    if not iso:
        return t["comun"]["fecha_pendiente"]
    try:
        a, m, d = (int(x) for x in iso.split("-"))
        meta = t["_meta"]
        return meta["formato_fecha"].format(dia=d, mes=meta["meses"][m - 1], anio=a)
    except (ValueError, IndexError):
        return iso


def mes_anio(iso: str, t: dict) -> str:
    a, m, _ = (int(x) for x in iso.split("-"))
    return f"{t['_meta']['meses'][m - 1]} {a}"


def rango_fechas(episodios: list[dict], t: dict) -> str:
    fechas = sorted(e["fecha_emision"] for e in episodios if e.get("fecha_emision"))
    if not fechas:
        return t["comun"]["fecha_pendiente"]
    ini, fin = mes_anio(fechas[0], t), mes_anio(fechas[-1], t)
    return ini if ini == fin else f"{ini} – {fin}"


def texto_episodios(n: int, t: dict) -> str:
    return t["comun"]["episodio_1"] if n == 1 else t["comun"]["episodios_n"].format(n=n)


def recortar(texto: str, largo: int = 158) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= largo else texto[: largo - 1].rstrip() + "…"


def enlace_contacto(contacto: str) -> str:
    """Convierte el contacto en un enlace: correo -> mailto:, URL -> tal cual."""
    contacto = (contacto or "").strip()
    if not contacto:
        return ""
    if es_url(contacto) or contacto.startswith("mailto:"):
        return contacto
    if "@" in contacto and " " not in contacto:
        return f"mailto:{contacto}"
    return ""


def script_tema() -> str:
    """Script que fija el tema antes del primer pintado (plantillas/_tema-inicial.js)."""
    return (RAIZ / "plantillas" / "_tema-inicial.js").read_text(encoding="utf-8").strip()


def construir_csp(script_inline: str) -> str:
    """Política de contenido. Todo el sitio es propio, así que casi todo es 'self'.
    El único script en línea (el del tema) se autoriza por su hash SHA-256:
    cualquier otro script inyectado queda bloqueado."""
    hash_script = base64.b64encode(hashlib.sha256(script_inline.encode("utf-8")).digest()).decode()
    return "; ".join([
        "default-src 'self'",
        f"script-src 'self' 'sha256-{hash_script}'",
        "style-src 'self'",
        "img-src 'self' data: https:",   # https: por imágenes alojadas fuera (imagen/posters/portada)
        "font-src 'self'",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ])


SCRIPT_TEMA = script_tema()
CSP = construir_csp(SCRIPT_TEMA)
# endregion


# region 3. RUTAS Y RENDERIZADO
PAGINAS_GENERADAS: list[tuple[str, str]] = []   # (idioma, ruta lógica) para el sitemap


def ruta_salida(lang: str, ruta: str) -> Path:
    base = SALIDA if lang == IDIOMA_DEFECTO else SALIDA / lang
    return base / ruta


def url_relativa(desde_dir: Path, pagina: Path) -> str:
    """URL relativa desde la carpeta de una página hasta otra página. Se enlaza
    la CARPETA (sin «index.html»): ../Anime/  ·  ./  ·  ../../en/"""
    destino = pagina.parent if pagina.name == "index.html" else pagina
    rel = os.path.relpath(destino, desde_dir).replace("\\", "/")
    return "./" if rel == "." else rel + "/"


def url_publica(lang: str, ruta: str) -> str:
    """URL absoluta (canonical, hreflang, sitemap). Sin «index.html»."""
    if ruta.endswith("index.html"):
        ruta = ruta[: -len("index.html")]
    prefijo = "" if lang == IDIOMA_DEFECTO else f"{lang}/"
    return f"{SITE_URL}/{prefijo}{ruta}"


def url_enlace(enlaces: dict, clave: str, lang: str) -> str:
    e = enlaces.get(clave)
    if not e:
        sys.exit(f"ERROR: i18n usa el enlace «{clave}», pero no existe en Data/enlaces.json")
    return e.get(f"url_{lang}") or e.get("url") or e.get(f"url_{IDIOMA_DEFECTO}") or ""


def resolver_enlaces(t: dict, lang: str, enlaces: dict) -> dict:
    """Copia de los textos con la URL de cada «enlace» ya resuelta desde Data/enlaces.json."""
    t = copy.deepcopy(t)
    listas = [c["items"] for c in t["footer"]["columnas"].values()] + [t["inicio"]["enlaces_oficiales"]]
    for lista in listas:
        for item in lista:
            if "enlace" in item:
                item["url"] = url_enlace(enlaces, item["enlace"], lang)
    return t


def og_imagen_url() -> str | None:
    """URL absoluta de la imagen para redes; None si no hay SITE_URL o no existe."""
    if not OG_IMAGEN:
        return None
    if es_url(OG_IMAGEN):
        return OG_IMAGEN
    if SITE_URL and (RAIZ / OG_IMAGEN).is_file():
        return f"{SITE_URL}/{OG_IMAGEN.lstrip('/')}"
    return None


def renderizar(lang, ruta, plantilla, textos, pagina, json_ld=None, **extra):
    t = textos[lang]
    destino = ruta_salida(lang, ruta)
    dir_pagina = destino.parent

    # Ruta hasta la raíz del sitio (donde viven assets/ y Data/): "", "../", "../../"…
    a_raiz = os.path.relpath(SALIDA, dir_pagina).replace("\\", "/")
    raiz = "" if a_raiz == "." else a_raiz + "/"

    def url(ruta_logica: str) -> str:
        """Enlace a otra página del MISMO idioma."""
        return url_relativa(dir_pagina, ruta_salida(lang, ruta_logica))

    idiomas = [{
        "codigo": otro,
        "etiqueta": textos[otro]["_meta"]["etiqueta_corta"],
        "nombre": t["idioma"]["cambiar_a"].format(idioma=textos[otro]["_meta"]["nombre_nativo"]),
        "href": url_relativa(dir_pagina, ruta_salida(otro, ruta)),
        "actual": otro == lang,
    } for otro in IDIOMAS]

    alternates, canonical = [], None
    if SITE_URL:
        canonical = url_publica(lang, ruta)
        alternates = [{"codigo": o, "url": url_publica(o, ruta)} for o in IDIOMAS]
        alternates.append({"codigo": "x-default", "url": url_publica(IDIOMA_DEFECTO, ruta)})

    nav = []
    for clave in ORDEN_NAV:
        ruta_nav = RUTA_ANIME if clave == "anime" else RUTA_MANGA if clave == "manga" else SECCIONES_PROXIMAMENTE.get(clave)
        if ruta_nav:
            nav.append({"clave": clave, "texto": t["nav"][clave], "href": url(ruta_nav),
                        "actual": pagina.get("seccion") == clave})

    html = ENV.get_template(plantilla).render(
        lang=lang, t=t, raiz=raiz, url=url, paginas={"inicio": RUTA_INICIO, "anime": RUTA_ANIME, "manga": RUTA_MANGA},
        pagina=pagina, idiomas=idiomas, nav=nav, canonical=canonical, alternates=alternates,
        contacto=CONTACTO, contacto_href=enlace_contacto(CONTACTO), og_imagen=og_imagen_url(),
        script_tema=SCRIPT_TEMA, csp=CSP if CSP_ACTIVA else None,
        json_ld=json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/") if (json_ld and SITE_URL) else None,
        **extra,
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8", newline="\n")
    PAGINAS_GENERADAS.append((lang, ruta))
# endregion


# region 4. CARPETA DE SALIDA
def limpiar_generado_antiguo():
    """Migración: versiones anteriores del generador escribían páginas sueltas por el
    proyecto y anotaban cada archivo en .generado.txt. Se borran solo esos archivos."""
    if not MANIFIESTO_ANTIGUO.exists():
        return
    carpetas = set()
    for linea in MANIFIESTO_ANTIGUO.read_text(encoding="utf-8").splitlines():
        ruta = RAIZ / linea.strip()
        if linea.strip() and ruta.is_file():
            ruta.unlink()
            carpetas.add(ruta.parent)
    for carpeta in sorted(carpetas, key=lambda c: len(c.parts), reverse=True):
        while carpeta != RAIZ and carpeta.is_dir() and not any(carpeta.iterdir()):
            carpeta.rmdir()
            carpeta = carpeta.parent
    MANIFIESTO_ANTIGUO.unlink()
    print("Migración: se eliminaron las páginas generadas por la versión anterior.")


def preparar_salida():
    """Vacía y recrea la carpeta de salida, con varias protecciones para no
    borrar nunca archivos tuyos por error."""
    if (not CARPETA_SALIDA or CARPETA_SALIDA in CARPETAS_PROPIAS or "/" in CARPETA_SALIDA
            or "\\" in CARPETA_SALIDA or CARPETA_SALIDA.startswith(".")):
        sys.exit(f"ERROR: CARPETA_SALIDA = «{CARPETA_SALIDA}» no es válida: usa un nombre de carpeta simple "
                 f"que no sea ninguna de {sorted(CARPETAS_PROPIAS)}.")
    limpiar_generado_antiguo()
    if SALIDA.exists():
        if MARCA_SALIDA.exists():
            shutil.rmtree(SALIDA)           # solo si la creó este script
        elif any(SALIDA.iterdir()):
            sys.exit(f"ERROR: la carpeta «{CARPETA_SALIDA}» ya existe, tiene archivos y no fue creada por este script.\n"
                     f"       Bórrala o renómbrala a mano y vuelve a ejecutar.")
    SALIDA.mkdir(parents=True, exist_ok=True)
    MARCA_SALIDA.write_text("Carpeta generada por generar_sitio.py: se borra y recrea en cada ejecución.\n", encoding="utf-8")


def copiar_recursos():
    """El sitio publicado necesita sus assets/ y Data/ dentro de la carpeta de salida."""
    for nombre in ("assets", "Data"):
        origen = RAIZ / nombre
        if origen.is_dir():
            shutil.copytree(origen, SALIDA / nombre)


def escribir_extras():
    """.nojekyll (GitHub Pages) y, con SITE_URL, sitemap.xml y robots.txt."""
    (SALIDA / ".nojekyll").touch()
    if not SITE_URL:
        return
    urls = sorted({url_publica(lang, ruta) for lang, ruta in PAGINAS_GENERADAS})
    hoy = date.today().isoformat()
    cuerpo = "\n".join(f"  <url><loc>{u}</loc><lastmod>{hoy}</lastmod></url>" for u in urls)
    (SALIDA / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{cuerpo}\n</urlset>\n',
        encoding="utf-8", newline="\n")
    (SALIDA / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n",
                                       encoding="utf-8", newline="\n")
# endregion


# region 5. CONSTRUCCIÓN DE PÁGINAS
def preparar_episodio(e: dict, lang: str, t: dict) -> dict:
    ep = dict(e)
    if lang == "es":
        ep["titulo_mostrar"], ep["titulo_lang"] = (
            (e["titulo_ingles"], "en") if e.get("titulo_ingles") else (e.get("titulo_espanol"), "es")
        )
    else:
        ep["titulo_mostrar"], ep["titulo_lang"] = (
            (e["titulo_ingles"], "en") if e.get("titulo_ingles") else (e.get("titulo_romaji"), "ja-Latn")
        )
    if not ep["titulo_mostrar"]:
        ep["titulo_mostrar"], ep["titulo_lang"] = t["comun"]["titulo_pendiente"], lang

    if lang == "en" and e.get("sinopsis_en"):
        ep["sinopsis_texto"], ep["sinopsis_lang"] = e["sinopsis_en"], "en"
    elif e.get("sinopsis"):
        ep["sinopsis_texto"], ep["sinopsis_lang"] = e["sinopsis"], "es"
    else:
        ep["sinopsis_texto"], ep["sinopsis_lang"] = None, lang

    ep["fecha_texto"] = fecha_larga(e.get("fecha_emision"), t)
    ep["pagina"] = pag_episodio(e["id"])

    ruta_img = (e.get("imagen") or "").strip()
    if es_url(ruta_img):                       # imagen alojada fuera del sitio
        dim = (0, 0)
    else:
        ruta_img = ruta_img.lstrip("/")
        dim = dimensiones(ruta_img) if ruta_img else None
    ep["imagen"] = ruta_img
    ep["imagen_existe"] = bool(dim)
    ep["imagen_ancho"], ep["imagen_alto"] = (dim if dim and dim[0] else (1000, 563))
    return ep


def generar_todo():
    enlaces = cargar_json(RAIZ / "Data" / "enlaces.json")
    textos = {l: resolver_enlaces(cargar_json(RAIZ / "i18n" / f"{l}.json"), l, enlaces) for l in IDIOMAS}
    datos_ep = cargar_json(RAIZ / "Data" / "episodios.json")
    arcos = cargar_json(RAIZ / "Data" / "story_arcs.json")
    personajes = cargar_json(RAIZ / "Data" / "personajes.json")["personajes"]
    ratings = cargar_json(RAIZ / "Data" / "ratings.json")
    rating_temp = {r["temporada_id"]: r.get("imdb_rating") for r in ratings.get("ratings_temporadas", [])}

    temporadas = datos_ep["temporadas"]
    todos = [e for temp in temporadas for e in temp["episodios"]]
    info_manga = arcos["info_general"]

    stats = {
        "episodios": len(todos),
        "personajes": len(personajes),
        "temporadas": sum(1 for temp in temporadas if float(temp["numero"]).is_integer()),
        "capitulos": info_manga["capitulos_totales"],
    }

    # Portadas de volúmenes: campo "portada" de cada volumen en story_arcs.json.
    portadas_manga = {}
    for v in arcos["volumenes"]:
        ruta = (v.get("portada") or "").strip()
        if es_url(ruta):
            portadas_manga[str(v["numero"])] = ruta
        elif ruta and (RAIZ / ruta.lstrip("/")).is_file():
            portadas_manga[str(v["numero"])] = ruta.lstrip("/")

    for lang in IDIOMAS:
        t = textos[lang]

        # ---------------- Inicio ----------------
        ld_inicio = {
            "@context": "https://schema.org", "@type": "WebSite",
            "name": t["sitio"]["nombre"], "url": url_publica(lang, RUTA_INICIO) if SITE_URL else "",
            "inLanguage": lang,
        }
        renderizar(lang, RUTA_INICIO, "inicio.html.jinja", textos,
                   {"titulo": t["inicio"]["titulo"], "descripcion": t["sitio"]["descripcion"], "seccion": "inicio"},
                   json_ld=ld_inicio, stats=stats)

        # ---------------- Anime: lista de temporadas ----------------
        tarjetas = []
        for temp in temporadas:
            sin_en = lang == "en" and temp.get("sinopsis_en")
            tarjetas.append({
                "numero": formato_numero(temp["numero"]),
                "nombre": temp.get("nombre"),
                "sinopsis": temp.get("sinopsis_en") if sin_en else temp.get("sinopsis"),
                "sinopsis_lang": "en" if sin_en else "es",
                "pagina": pag_temporada(temp["numero"]),
                "episodios_texto": texto_episodios(len(temp["episodios"]), t),
                "fechas": rango_fechas(temp["episodios"], t),
                "posters": posters_temporada(temp),
            })
        renderizar(lang, RUTA_ANIME, "anime_inicio.html.jinja", textos,
                   {"titulo": t["anime"]["titulo"], "descripcion": t["anime"]["descripcion"], "seccion": "anime"},
                   temporadas=tarjetas)

        # ---------------- Temporadas y episodios ----------------
        for temp in temporadas:
            num = formato_numero(temp["numero"])
            nombre = temp.get("nombre")
            eps = [preparar_episodio(e, lang, t) for e in temp["episodios"]]
            titulo_h1 = (t["temporada"]["titulo"].format(numero=num, nombre=nombre) if nombre
                         else t["temporada"]["titulo_sin_nombre"].format(numero=num))
            partes = [texto_episodios(len(eps), t), rango_fechas(temp["episodios"], t)]
            nota = rating_temp.get(temp["id"])
            if nota:
                partes.append(t["temporada"]["imdb"].format(nota=nota))
            sin_en = lang == "en" and temp.get("sinopsis_en")
            descripcion = recortar((temp.get("sinopsis_en") if sin_en else temp.get("sinopsis")) or titulo_h1)

            renderizar(lang, pag_temporada(temp["numero"]), "temporada.html.jinja", textos,
                       {"titulo": f"{titulo_h1} — {t['sitio']['nombre']}", "descripcion": descripcion, "seccion": "anime"},
                       titulo_h1=titulo_h1, meta_texto=" · ".join(partes), episodios=eps)

        orden = [(temp, e) for temp in temporadas for e in temp["episodios"]]
        preparados = {e["id"]: preparar_episodio(e, lang, t) for _, e in orden}
        for i, (temp, e) in enumerate(orden):
            ep = preparados[e["id"]]
            anterior = preparados[orden[i - 1][1]["id"]] if i > 0 else None
            siguiente = preparados[orden[i + 1][1]["id"]] if i < len(orden) - 1 else None
            descripcion = recortar(ep["sinopsis_texto"]) if ep["sinopsis_texto"] else t["episodio"]["desc_base"].format(
                titulo=ep["titulo_mostrar"], n=e["numero_episodio"], temporada=formato_numero(temp["numero"]))
            ld = {
                "@context": "https://schema.org", "@type": "TVEpisode",
                "name": ep["titulo_mostrar"], "episodeNumber": e["numero_episodio"],
                "datePublished": e.get("fecha_emision") or None, "inLanguage": lang,
                "partOfSeason": {"@type": "TVSeason", "seasonNumber": temp["numero"]},
                "partOfSeries": {"@type": "TVSeries", "name": "Dr. STONE"},
            }
            ld = {k: v for k, v in ld.items() if v is not None}
            renderizar(lang, pag_episodio(e["id"]), "episodio.html.jinja", textos,
                       {"titulo": f"{e['numero_absoluto']}. {ep['titulo_mostrar']} — {t['sitio']['nombre']}",
                        "descripcion": descripcion, "seccion": "anime", "og_tipo": "video.episode"},
                       json_ld=ld, episodio=ep, anterior=anterior, siguiente=siguiente,
                       temporada={"numero": formato_numero(temp["numero"]), "pagina": pag_temporada(temp["numero"])})

        # ---------------- Manga ----------------
        n_arcos = len(arcos["arcos_argumentales"])
        n_vols = info_manga["volumenes_totales"]
        n_caps = info_manga["capitulos_totales"]
        anio_ini = info_manga["fecha_inicio_publicacion"][:4]
        anio_fin = info_manga["fecha_fin_publicacion"][:4]
        tm = t["manga"]
        tarjetas_manga = [
            {"pagina": RUTAS_MANGA_SUB["arcos"], "simbolo": tm["tarjetas"]["arcos"]["simbolo"], "nombre": tm["tarjetas"]["arcos"]["nombre"],
             "desc": tm["tarjetas"]["arcos"]["desc"].format(n=n_arcos)},
            {"pagina": RUTAS_MANGA_SUB["capitulos"], "simbolo": tm["tarjetas"]["capitulos"]["simbolo"],
             "nombre": tm["tarjetas"]["capitulos"]["nombre"].format(n=n_caps), "desc": tm["tarjetas"]["capitulos"]["desc"]},
            {"pagina": RUTAS_MANGA_SUB["volumenes"], "simbolo": tm["tarjetas"]["volumenes"]["simbolo"], "nombre": tm["tarjetas"]["volumenes"]["nombre"],
             "desc": tm["tarjetas"]["volumenes"]["desc"].format(n=n_vols)},
        ]
        renderizar(lang, RUTA_MANGA, "manga_inicio.html.jinja", textos,
                   {"titulo": tm["titulo"], "descripcion": tm["descripcion"], "seccion": "manga"},
                   manga={"capitulos": n_caps, "volumenes": n_vols, "arcos": n_arcos, "anios": f"{anio_ini}–{anio_fin}"},
                   autores=tm["autores"].format(historia=info_manga["autor_historia"], arte=info_manga["autor_arte"],
                                                editorial=info_manga["editorial"], revista=info_manga["revista"]),
                   tarjetas=tarjetas_manga)

        i18n_manga = json.dumps({
            "lang": lang, "meses": t["_meta"]["meses"], "formato_fecha": t["_meta"]["formato_fecha"],
            "fecha_pendiente": t["comun"]["fecha_pendiente"], "textos": t["manga"]["js"],
        }, ensure_ascii=False).replace("</", "<\\/")
        for clave, ruta_sub in RUTAS_MANGA_SUB.items():
            bloque = tm[clave]
            renderizar(lang, ruta_sub, f"manga_{clave}.html.jinja", textos,
                       {"titulo": bloque["titulo"], "descripcion": bloque["descripcion"], "seccion": "manga"},
                       i18n_manga_json=i18n_manga,
                       portadas_json=json.dumps(portadas_manga).replace("</", "<\\/"))

        # ---------------- Secciones "Próximamente" ----------------
        for clave, ruta_sec in SECCIONES_PROXIMAMENTE.items():
            sec = t["proximamente"]["secciones"][clave]
            renderizar(lang, ruta_sec, "proximamente.html.jinja", textos,
                       {"titulo": f"{sec['h1']} — {t['sitio']['nombre']}", "descripcion": sec["descripcion"], "seccion": clave},
                       h1=sec["h1"], simbolo=sec["simbolo"], texto=t["proximamente"]["texto"],
                       volver_href=None, volver_texto=None)
# endregion


# region 6. PRINCIPAL
def main() -> int:
    preparar_salida()
    generar_todo()
    copiar_recursos()
    escribir_extras()
    print(f"Listo: {len(PAGINAS_GENERADAS)} páginas en {len(IDIOMAS)} idiomas → {CARPETA_SALIDA}/"
          f"{'  (con CSP)' if CSP_ACTIVA else ''}")

    import validar_sitio
    pendientes = validar_sitio.escribir_informe_imagenes()
    print(f"Imágenes pendientes: {pendientes} (detalle en IMAGENES_PENDIENTES.md)")

    if "--sin-validar" in sys.argv:
        return 0
    print()
    return validar_sitio.main()


if __name__ == "__main__":
    sys.exit(main())
# endregion
