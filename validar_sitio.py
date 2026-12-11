"""
validar_sitio.py — Revisa que los datos y las páginas generadas estén en sincronía.

Se ejecuta solo al final de generar_sitio.py, pero también puedes lanzarlo a mano:

    python validar_sitio.py            # datos + enlaces del sitio ya generado
    python validar_sitio.py --datos    # solo los JSON

Niveles:
    ERROR  -> algo está roto (enlace que no existe, dato obligatorio ausente).
    AVISO  -> falta contenido o hay una inconsistencia que conviene revisar.
    INFO   -> contexto útil (por ejemplo, cuántas imágenes faltan).
"""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

RAIZ = Path(__file__).parent
DATA = RAIZ / "Data"

try:
    import configuracion as _cfg
except ImportError:
    _cfg = None
SALIDA = RAIZ / (getattr(_cfg, "CARPETA_SALIDA", "") or "Dr_STONE_FanWEB")   # sitio generado


def _json(nombre):
    with open(DATA / nombre, encoding="utf-8") as f:
        return json.load(f)


# ----------------------------------------------------------------------------
# 1) Datos
# ----------------------------------------------------------------------------
def validar_datos() -> list[tuple[str, str]]:
    r: list[tuple[str, str]] = []
    eps_json = _json("episodios.json")
    ratings = _json("ratings.json")
    arcos = _json("story_arcs.json")

    ids, absolutos = [], []
    sin_imagen = 0
    for t in eps_json["temporadas"]:
        for campo in ("nombre", "sinopsis", "sinopsis_en"):
            if not t.get(campo):
                r.append(("AVISO", f"Temporada {t['numero']}: falta el campo '{campo}'."))
        if "cantidad_posters" in t:
            r.append(("AVISO", f"Temporada {t['numero']}: 'cantidad_posters' ya no se usa; ejecuta actualizar_imagenes_json.py."))
        for e in t["episodios"]:
            ids.append(e["id"])
            absolutos.append(e["numero_absoluto"])
            ruta = e.get("imagen") or ""
            if ruta.startswith("/"):
                r.append(("ERROR", f"{e['id']}: la ruta de imagen empieza con '/' ({ruta}); ejecuta actualizar_imagenes_json.py."))
            elif ruta and not (RAIZ / ruta).exists():
                sin_imagen += 1
            if not e.get("titulo_ingles") and not e.get("titulo_espanol"):
                r.append(("AVISO", f"{e['id']}: sin título en inglés ni en español."))

    for i in sorted({x for x in ids if ids.count(x) > 1}):
        r.append(("ERROR", f"id de episodio duplicado: {i}"))
    esperados = list(range(1, len(absolutos) + 1))
    if sorted(absolutos) != esperados:
        r.append(("AVISO", "numero_absoluto no es una secuencia continua 1..N (hay huecos o repetidos)."))
    if sin_imagen:
        r.append(("INFO", f"{sin_imagen} de {len(ids)} episodios aún no tienen su imagen en assets/img/anime/ (se muestran con el número)."))

    # ratings.json vs episodios.json
    por_id = {e["id"]: e for t in eps_json["temporadas"] for e in t["episodios"]}
    ids_temp = {t["id"] for t in eps_json["temporadas"]}
    for x in ratings.get("ratings_episodios", []):
        e = por_id.get(x["episodio_id"])
        if not e:
            r.append(("ERROR", f"ratings.json: episodio inexistente {x['episodio_id']}"))
        elif e.get("imdb_rating") != x.get("imdb_rating"):
            r.append(("AVISO", f"{x['episodio_id']}: imdb_rating distinto en episodios.json ({e.get('imdb_rating')}) y ratings.json ({x.get('imdb_rating')})."))
    for x in ratings.get("ratings_temporadas", []):
        if x["temporada_id"] not in ids_temp:
            r.append(("ERROR", f"ratings.json: temporada inexistente {x['temporada_id']}"))

    # manga
    for v in arcos["volumenes"]:
        if (v.get("portada") or "").startswith("/"):
            r.append(("ERROR", f"Manga vol. {v['numero']}: la ruta de portada empieza con '/' ({v['portada']})."))
        esperado = v["capitulo_fin"] - v["capitulo_inicio"] + 1
        if v["numero_capitulos"] != esperado:
            r.append(("AVISO", f"Manga vol. {v['numero']}: numero_capitulos={v['numero_capitulos']} pero el rango {v['capitulo_inicio']}–{v['capitulo_fin']} son {esperado}."))
    sin_en = [a["nombre_ingles"] for a in arcos["arcos_argumentales"] if (a.get("sinopsis") or "").strip() and not (a.get("sinopsis_en") or "").strip()]
    if sin_en:
        r.append(("AVISO", f"Arcos con sinopsis en español pero sin sinopsis_en: {', '.join(sin_en)}"))
    sin_sinopsis = sum(1 for a in arcos["arcos_argumentales"] if not (a.get("sinopsis") or "").strip())
    if sin_sinopsis:
        r.append(("INFO", f"{sin_sinopsis} arcos del manga sin sinopsis."))
    return r


# ----------------------------------------------------------------------------
# 2b) Compatibilidad con la Content-Security-Policy
# ----------------------------------------------------------------------------
class _Csp(HTMLParser):
    """Busca todo lo que una CSP estricta bloquearía: estilos en línea,
    manejadores onclick=…, <style>, y scripts en línea que no sean el del tema."""

    TIPOS_DATOS = {"application/json", "application/ld+json"}

    def __init__(self):
        super().__init__()
        self.problemas: list[str] = []
        self.scripts_en_linea: list[str] = []
        self.csp: str | None = None
        self._en_script = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for nombre in a:
            if nombre == "style":
                self.problemas.append("atributo style=")
            elif nombre.startswith("on"):
                self.problemas.append(f"manejador {nombre}=")
        if tag == "style":
            self.problemas.append("bloque <style>")
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "content-security-policy":
            self.csp = a.get("content")
        if tag == "script" and not a.get("src") and a.get("type", "") not in self.TIPOS_DATOS:
            self._en_script = []

    def handle_data(self, data):
        if self._en_script is not None:
            self._en_script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._en_script is not None:
            self.scripts_en_linea.append("".join(self._en_script))
            self._en_script = None


def validar_csp(archivos_html: list[Path]) -> list[tuple[str, str]]:
    import base64
    import hashlib
    r: list[tuple[str, str]] = []
    tema = (RAIZ / "plantillas" / "_tema-inicial.js").read_text(encoding="utf-8").strip()
    hash_esperado = "sha256-" + base64.b64encode(hashlib.sha256(tema.encode("utf-8")).digest()).decode()
    con_csp = 0
    for ruta in archivos_html:
        if "plantillas" in ruta.parts:
            continue
        p = _Csp()
        p.feed(ruta.read_text(encoding="utf-8"))
        nombre = ruta.relative_to(SALIDA)
        for problema in sorted(set(p.problemas)):
            r.append(("ERROR", f"{nombre}: {problema} (la CSP lo bloquearía)"))
        extra = [x for x in p.scripts_en_linea if x.strip() != tema]
        if extra:
            r.append(("ERROR", f"{nombre}: script en línea no autorizado por la CSP"))
        if p.csp:
            con_csp += 1
            if hash_esperado not in p.csp:
                r.append(("ERROR", f"{nombre}: el hash de la CSP no coincide con el script del tema"))
    if con_csp:
        r.append(("INFO", f"CSP presente y consistente en {con_csp} páginas."))
    return r


def _claves(d, prefijo=""):
    out = set()
    for k, v in d.items():
        ruta = f"{prefijo}{k}"
        if isinstance(v, dict):
            out |= _claves(v, ruta + ".")
        else:
            out.add(ruta)
    return out


def validar_i18n() -> list[tuple[str, str]]:
    """Todos los idiomas deben tener exactamente las mismas claves de texto."""
    r: list[tuple[str, str]] = []
    archivos = sorted((RAIZ / "i18n").glob("*.json"))
    base = {a.stem: _claves(json.loads(a.read_text(encoding="utf-8"))) for a in archivos}
    referencia = base.get("es", set())
    for idioma, claves in base.items():
        for falta in sorted(referencia - claves):
            r.append(("ERROR", f"i18n/{idioma}.json: falta la clave «{falta}»"))
        for sobra in sorted(claves - referencia):
            r.append(("AVISO", f"i18n/{idioma}.json: clave «{sobra}» que no existe en es.json"))
    enlaces = _json("enlaces.json")
    usados = set(re.findall(r'"enlace":\s*"([^"]+)"', " ".join(a.read_text(encoding="utf-8") for a in archivos)))
    for clave in sorted(usados - set(enlaces)):
        r.append(("ERROR", f"Data/enlaces.json: falta el enlace «{clave}» usado en i18n"))
    return r


# ----------------------------------------------------------------------------
# 2) Enlaces internos de las páginas generadas
# ----------------------------------------------------------------------------
class _Enlaces(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag in ("a", "link") and a.get("href"):
            self.refs.append(a["href"])
        if tag in ("img", "script", "source") and a.get("src"):
            self.refs.append(a["src"])


def _es_externo(ref: str) -> bool:
    return ref.startswith(("http://", "https://", "mailto:", "tel:", "data:", "//", "javascript:"))


def validar_enlaces(archivos_html: list[Path]) -> list[tuple[str, str]]:
    r: list[tuple[str, str]] = []
    rotos: dict[str, set[str]] = {}
    for ruta in archivos_html:
        p = _Enlaces()
        p.feed(ruta.read_text(encoding="utf-8"))
        for ref in p.refs:
            if _es_externo(ref):
                continue
            if ref.startswith("#"):
                if ref[1:] not in p.ids:
                    r.append(("ERROR", f"{ruta.relative_to(SALIDA)}: ancla inexistente {ref}"))
                continue
            destino = unquote(urlparse(ref).path)
            if not destino:
                continue
            objetivo = (ruta.parent / destino).resolve()
            if objetivo.is_dir():            # enlace a una carpeta: debe tener index.html
                objetivo = objetivo / "index.html"
            if not objetivo.exists():
                rotos.setdefault(destino, set()).add(str(ruta.relative_to(SALIDA)))
    for destino, paginas in sorted(rotos.items()):
        ejemplo = sorted(paginas)[0]
        r.append(("ERROR", f"enlace roto «{destino}» en {len(paginas)} página(s), p. ej. {ejemplo}"))

    # tipografías referenciadas desde el CSS
    for css in (RAIZ / "assets" / "css").glob("*.css"):
        for m in re.finditer(r'url\("?([^")]+)"?\)', css.read_text(encoding="utf-8")):
            if not _es_externo(m.group(1)) and not (css.parent / m.group(1)).resolve().exists():
                r.append(("ERROR", f"{css.name}: recurso inexistente {m.group(1)}"))
    return r


# ----------------------------------------------------------------------------
# 3) Informe de imágenes pendientes (IMAGENES_PENDIENTES.md)
# ----------------------------------------------------------------------------
def _existe_o_url(ruta: str) -> bool:
    ruta = (ruta or "").strip()
    return bool(ruta) and (ruta.startswith(("http://", "https://")) or (RAIZ / ruta.lstrip("/")).is_file())


def escribir_informe_imagenes() -> int:
    """Escribe IMAGENES_PENDIENTES.md con cada imagen que falta, el archivo
    exacto donde ponerla y el campo del JSON que se puede cambiar en su lugar.
    Devuelve cuántas faltan."""
    eps = _json("episodios.json")
    manga = _json("story_arcs.json")
    lineas: list[str] = []
    total = 0

    lineas += [
        "# Imágenes pendientes",
        "",
        "Archivo generado automáticamente por `generar_sitio.py` (no lo edites).",
        "",
        "**Cómo agregar una imagen** — elige una de las dos formas:",
        "1. Copia el archivo a la ruta exacta indicada abajo (nombre y carpeta), y regenera con `python generar_sitio.py`.",
        "2. O cambia el campo indicado en el JSON por la ruta que prefieras (relativa a la raíz del sitio, sin `/` inicial) o por una URL `https://…`.",
        "",
    ]

    # Episodios
    faltan_eps = []
    for t in eps["temporadas"]:
        for e in t["episodios"]:
            if not _existe_o_url(e.get("imagen")):
                faltan_eps.append((t["numero"], e))
    total += len(faltan_eps)
    lineas += [f"## Episodios — {len(faltan_eps)} pendientes", "",
               "Campo: `imagen` de cada episodio en `Data/episodios.json`. Proporción recomendada 16:9 (p. ej. 1000×563).", ""]
    actual = None
    for num, e in faltan_eps:
        if num != actual:
            actual = num
            lineas += ["", f"**Temporada {num}**", ""]
        lineas.append(f"- `{e['id']}` → `{e.get('imagen') or '(campo vacío)'}`")
    lineas.append("")

    # Posters de temporada
    sin_poster = []
    for t in eps["temporadas"]:
        explicitos = [r for r in (t.get("posters") or []) if _existe_o_url(r)]
        carpeta = RAIZ / "assets" / "img" / "anime" / f"s{int(t['numero']) if float(t['numero']).is_integer() else t['numero']}_img_covers"
        en_carpeta = carpeta.is_dir() and any(carpeta.iterdir())
        if not explicitos and not en_carpeta:
            sin_poster.append((t, carpeta.relative_to(RAIZ).as_posix()))
    total += len(sin_poster)
    lineas += [f"## Posters de temporada — {len(sin_poster)} temporadas sin poster", "",
               "Pon los archivos en la carpeta indicada (se muestran todos, en orden alfabético) o lista rutas/URLs en el campo `posters` de la temporada. Proporción vertical 2:3.", ""]
    for t, carpeta in sin_poster:
        lineas.append(f"- Temporada {t['numero']} ({t.get('nombre', '')}) → carpeta `{carpeta}/`  ·  campo `posters` de `{t['id']}`")
    lineas.append("")

    # Portadas del manga
    faltan_vols = [v for v in manga["volumenes"] if not _existe_o_url(v.get("portada"))]
    total += len(faltan_vols)
    lineas += [f"## Portadas del manga — {len(faltan_vols)} pendientes", "",
               "Campo: `portada` de cada volumen en `Data/story_arcs.json`. Proporción vertical 2:3.", ""]
    lineas += [f"- Vol. {v['numero']} → `{v.get('portada') or '(campo vacío)'}`" for v in faltan_vols]
    lineas.append("")

    # Imagen para redes
    og = "assets/img/og-default.jpg"
    if not (RAIZ / og).is_file():
        total += 1
        lineas += ["## Imagen para redes sociales — 1 pendiente", "",
                   f"- `{og}` (1200×630). Se usa como vista previa al compartir el sitio; requiere `SITE_URL` en `generar_sitio.py`.", ""]

    (RAIZ / "IMAGENES_PENDIENTES.md").write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    return total


def imprimir(resultados: list[tuple[str, str]]) -> int:
    errores = 0
    for nivel in ("ERROR", "AVISO", "INFO"):
        for n, msg in resultados:
            if n == nivel:
                print(f"  [{n}] {msg}")
                errores += n == "ERROR"
    if not resultados:
        print("  Todo en orden.")
    return errores


def main() -> int:
    print("Validando datos...")
    res = validar_datos() + validar_i18n()
    if "--datos" not in sys.argv:
        print("Validando enlaces de las páginas generadas...")
        if not SALIDA.is_dir():
            print(f"  [ERROR] no existe la carpeta {SALIDA.name}/. Ejecuta primero: python generar_sitio.py")
            return 1
        htmls = [p for p in SALIDA.rglob("*.html")]
        res += validar_enlaces(htmls)
        res += validar_csp(htmls)
    return 1 if imprimir(res) else 0


if __name__ == "__main__":
    sys.exit(main())
