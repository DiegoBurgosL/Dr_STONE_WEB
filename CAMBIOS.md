# Dr. STONE Wiki — informe de cambios

## 1. Flujo de trabajo (lo único que debes recordar)

```
editar  plantillas/*.jinja · i18n/*.json · Data/*.json · assets/css · assets/js
   ↓
python generar_sitio.py        (o en VS Code: Ctrl+Shift+B)
   ↓
Live Server  →  abrir Dr_STONE_FanWEB/index.html
```

`generar_sitio.py` crea en `Dr_STONE_FanWEB/` el sitio completo (las 220 páginas) (110 en español + 110 en inglés), escribe
`IMAGENES_PENDIENTES.md` y al final ejecuta `validar_sitio.py` (datos, textos i18n y enlaces internos). Nunca edites a mano
nada dentro de `Dr_STONE_FanWEB/`: la carpeta se borra y se recrea en cada ejecución.

**Tus ajustes** (URL pública y contacto legal) van en `configuracion.py`, un archivo que no se
sobrescribe al recibir versiones nuevas de `generar_sitio.py`. En GitHub Actions, la variable
`SITE_URL` del flujo tiene prioridad.

Otros comandos:
- `python verificar_contraste.py` — informe WCAG de la paleta (modo claro y oscuro).
- `python actualizar_imagenes_json.py` — normaliza las rutas `imagen` de los episodios.
- `python obtener_calificaciones_omdb.py` — ratings de IMDb (requiere `OMDB_API_KEY`).

## 2. Tema claro / oscuro / sistema

- `assets/css/theme.css` contiene tus 10 valores EXACTOS (`--text`, `--background`,
  `--primary`, `--secondary`, `--accent` en claro y oscuro). Es la única paleta del sitio.
- Todo lo demás se **deriva** con `color-mix()` (sin tonos nuevos): `--text-muted`,
  `--border`, `--border-strong`, `--secondary-hover`, `--accent-hover`, `--overlay`…
- Tres derivados necesarios por contraste (los tonos base no se tocan):
  - `--accent-text` (claro): mezcla 60 % `--accent` + 40 % `--text` ≈ `#8D540F`.
  - `--secondary-text` (oscuro): mezcla 84 % `--secondary` + 16 % `--text` ≈ `#589376`.
  - `--on-accent`: color del texto sobre relleno `--accent` (`--text` en claro,
    `--background` en oscuro).
- Roles: `--background` fondo · `--primary` tarjetas, header y footer · `--secondary` líneas,
  bordes y (vía `--secondary-text`) enlaces y títulos de marca · `--accent` rellenos
  (botón primario, logo, números) y (vía `--accent-text`) detalles en texto.
- **Sin parpadeo (FOUC):** un script de 12 líneas incrustado en el `<head>` de cada página fija
  `data-theme` antes del primer pintado. Orden de decisión: elección guardada
  (`localStorage`, clave `dr-stone-theme`) → `prefers-color-scheme`. Si el usuario elige
  «Auto», la página sigue los cambios del sistema en vivo. Sin JavaScript, una media query
  CSS sigue al sistema igualmente. `localStorage` está dentro de `try/catch`.
- Se migra la clave antigua `dr-stone-tema` (claro/oscuro) a la nueva.
- Los atributos son `data-theme` (aplicado: `light|dark`) y `data-theme-mode`
  (elegido: `system|light|dark`). Renombrar el atributo no cambia nada visible; se adoptó
  `data-theme` por ser la convención estándar y coherente con los tokens en inglés.

### Contraste (WCAG 2.x) — resultado de `verificar_contraste.py`
34 combinaciones evaluadas (17 por modo): **todas cumplen AA**. Las que **no** cumplirían con
los tonos base sin derivar son: `--accent` como texto en modo claro (2,69:1 → `--accent-text`
5,21:1) y `--secondary` como texto en modo oscuro (3,97:1 → `--secondary-text` 5,09:1).
Auditoría automática con axe-core (WCAG 2.0/2.1 A y AA + buenas prácticas) en 10 páginas ×
2 temas: **0 violaciones**.

## 3. Arquitectura y correcciones

| Problema encontrado | Solución |
|---|---|
| `episodios.json` sin `nombre/sinopsis` de temporada → grilla de temporadas **vacía** | Campos agregados (`nombre`, `sinopsis`, `sinopsis_en`). **Revisa los textos**: son borradores sin spoilers. |
| Rutas `imagen` con `/assets/…` (rompen en GitHub Pages) | Normalizadas sin barra inicial; el generador solo muestra imágenes que existen (sin 404 ni `onerror`). |
| 4 secciones del menú daban 404 | Páginas «Próximamente» generadas (quitar de `SECCIONES_PROXIMAMENTE` al construirlas). |
| `Manga/arcos|capitulos|volumenes.html` no existían | Creadas con tus `manga-*.js`, ahora bilingües (es/en) y con orden de capítulos configurable. |
| `generar_anime.py` ponía `imdb_rating: None` (borraba ratings) | Reemplazado por `generar_sitio.py`, que respeta los ratings del JSON. |
| `obtener_calificaciones_omdb.py` borraba ratings si OMDb fallaba, `http://` y API key en el código | Conserva valores, usa `https://` y exige `OMDB_API_KEY` por variable de entorno. Para el especial Ryusui solo acepta títulos que contengan «Ryusui». |
| Header/footer triplicados (partials + `fetch` + plantillas) | Un único origen (`plantillas/_header|_footer`), incrustado en el HTML: sin petición extra, sin salto de diseño, la navegación existe aunque falle el JS. (Las páginas de manga cargan JSON con `fetch`, así que esas necesitan Live Server o un hosting.) |
| `tema.js` al final del `<body>` | Script de tema en el `<head>` + `assets/js/site.js` (`defer`) para controles. |
| Menú móvil con estilos inline, sin ARIA | `aria-expanded`, Escape, cierra al elegir enlace. |
| Google Fonts (`@import`, 3 familias) | Autoalojadas (WOFF2 latino, 6 archivos ≈ 124 KB, licencia OFL incluida) con `preload`. |
| Sin favicon / OG / canonical / theme-color | Añadidos (`canonical`, `hreflang`, `sitemap.xml`, `robots.txt` cuando defines `SITE_URL`). |
| Sin `index.html` (GitHub Pages lo necesita) | `index.html` es ahora el inicio (antes `home.html`). |
| 27 `style=` y `onerror=` inline | Eliminados (clases CSS y listeners): permite una CSP estricta. |
| Modal del manga sin foco ni teclado | `role="dialog"`, foco al abrir, trampa de Tab, Escape, devuelve el foco. |
| Cifras fijas («4 temporadas», «232 capítulos») | Calculadas desde los JSON al generar. |
| Portadas `cover_N.jpg` esperadas por convención | El generador lee la carpeta `s{N}_img_covers/` (sin duplicar `.jpg`/`.webp`). |

Archivos **eliminados**: `partials/`, `home.html`, `generar_anime.py`, `assets/js/{tema,partials,seasons,season-episodes,home}.js`.

## 4. Enlaces oficiales y aviso legal

- **Todas las URLs viven en `Data/enlaces.json`** (una sola fuente). Cada enlace tiene `url`, o
  `url_es` / `url_en` si cambia por idioma (Crunchyroll, Netflix, Prime Video, Disney+ y Apple TV).
  Los textos están en `i18n/*.json` y apuntan a la URL con `"enlace": "<clave>"`.
- Footer en 5 bloques: creadores y editorial · anime oficial · leer el manga legalmente ·
  ver el anime legalmente (con «La disponibilidad puede variar según tu país o región») · bases de datos.
- Franja **«Enlaces oficiales»** en el inicio, sobre el título (Inagaki, Boichi, web oficial,
  MANGA Plus, anime en X, Crunchyroll y «Ver todos», que baja al footer). Para cambiar los
  chips edita `inicio.enlaces_oficiales` en `i18n/es.json` y `i18n/en.json`.
- Aviso legal con la línea «© Kome Studio, Boichi/SHUEISHA, Dr.STONE Project. Proyecto sin fines
  de lucro hecho por fans.» (`footer.legal_copy`).
- Comprobación: TMS (`tmsanime.com/project/dr-stone`) se verificó en la web (incluye el mismo
  © y el enlace de Hulu); MANGA Plus responde pero es una app JS, así que no se pudo leer el título.
  El resto son los enlaces que enviaste.

## 5. Inglés y otros idiomas

**Estado:** el sitio completo está en inglés, incluido el manga (arcos, capítulos, volúmenes).

Dónde está cada cosa:
| Qué | Dónde |
|---|---|
| Menús, botones, footer, textos de páginas | `i18n/en.json` (mismas claves que `es.json`) |
| Textos de los scripts del manga | `i18n/en.json` → `manga.js` |
| Sinopsis de temporada / episodio | `Data/episodios.json` → `sinopsis_en` |
| Sinopsis y eventos de arcos | `Data/story_arcs.json` → `sinopsis_en`, `eventos_clave_en` |
| URLs que cambian por idioma | `Data/enlaces.json` → `url_en` |

Cómo traducir contenido nuevo: escribe el texto en el campo `_en` y ejecuta `python generar_sitio.py`.
Si falta una traducción, la página muestra el español marcado con `lang="es"` y un aviso
(«Text available in Spanish only»); `validar_sitio.py` avisa de los arcos con sinopsis en español sin `_en`.
`validar_sitio.py` también comprueba que `en.json` tenga exactamente las mismas claves que `es.json`.

**Qué falta traducir (datos):** sinopsis de 94 episodios (solo el 1.º está en ambos idiomas) y las
sinopsis/eventos de 13 arcos (aún vacíos en español).

**Inglés como idioma principal:** en `generar_sitio.py` pon `IDIOMA_DEFECTO = "en"` y regenera. El
inglés pasa a la raíz (`index.html`) y el español a `es/`. El generador borra solo lo que
generó antes (`.generado.txt`). Probado en una copia.

**Agregar otro idioma** (pt, ja…): copia `i18n/en.json` a `i18n/pt.json`, tradúcelo, añade `"pt"`
a `IDIOMAS` y ejecuta el generador. El validador te dirá qué claves faltan.

## 6. Orden de capítulos del manga

`Manga/capitulos.html` tiene dos controles (se recuerdan en el navegador):
- **Agrupar por:** Volumen · Arco · Sin agrupar.
- **Orden:** Ascendente · Descendente.
Para agregar otra forma (p. ej. por fecha de publicación) mira el comentario al inicio de
`assets/js/manga-capitulos.js`: una función en `GRUPOS`, un botón en `OPCIONES_AGRUPAR` y sus textos en `i18n`.

## 7. Imágenes: solo agrega la ruta o el archivo

`IMAGENES_PENDIENTES.md` (se actualiza en cada build) lista cada imagen que falta, con su ruta
exacta y el campo del JSON. Para cada una puedes: **(a)** copiar el archivo a esa ruta, o
**(b)** escribir otra ruta (relativa a la raíz, sin `/` inicial) o una URL `https://…` en el campo:

| Imagen | Campo | Proporción |
|---|---|---|
| Miniatura de episodio | `imagen` en `Data/episodios.json` | 16:9 |
| Posters de temporada | `posters` (lista) en cada temporada, o archivos en `assets/img/anime/s{N}_img_covers/` | 2:3 |
| Portada de volumen | `portada` en `Data/story_arcs.json` | 2:3 |
| Vista previa para redes | `assets/img/og-default.jpg` (o cambia `OG_IMAGEN` en el generador) | 1200×630 |

El generador solo muestra las que existen (sin 404). `actualizar_imagenes_json.py` rellena rutas
vacías con la convención y **no pisa** las que hayas escrito (usa `--forzar` para reescribirlas todas).
Un favicon propio: reemplaza `assets/img/favicon.svg`.

## 8. Publicar (recomendación: GitHub Pages)

Todas las rutas son relativas: el mismo build sirve en cualquier hosting.
1. Crea un repositorio público en GitHub (p. ej. `Dr_STONE_WEB`) y sube **toda** la carpeta
   (incluidas las páginas generadas y `.nojekyll`).
2. Settings › Pages › «Deploy from a branch» › `main` / `/ (root)`. En ~1 min queda en
   `https://TU_USUARIO.github.io/Dr_STONE_WEB/`.
3. Pon esa URL en `SITE_URL` (`generar_sitio.py`), regenera y sube de nuevo: activa canonical,
   hreflang, `sitemap.xml`, `robots.txt` y la imagen para redes.
4. Cada cambio: editar → `python generar_sitio.py` → `git add . && git commit && git push`.
GitHub distingue mayúsculas (`Anime/` ≠ `anime/`). Alternativa: Cloudflare Pages (mismo flujo,
dominio propio y cabeceras personalizables). Ten en cuenta que un repositorio público muestra
también tus imágenes: usa solo material que puedas publicar.

## 9. Pendiente

1. Imágenes (ver `IMAGENES_PENDIENTES.md`) y una imagen propia para redes.
2. Traducir al inglés las sinopsis de episodios y escribir las 13 sinopsis de arcos (es/en).
3. Secciones «Próximamente»: Personajes, Ciencia, Calificaciones, Timeline.
4. «Dr.STONE TERRAFORMING»: anunciado el 10-oct-2026 (lo confirma TMS). Agrégalo a `episodios.json` cuando haya datos.
5. Si el repo es público: regenerar la API key de OMDb que estaba en el código antiguo.
6. Datos: se corrigieron erratas evidentes en `story_arcs.json` (acentos en eventos de los arcos 1–2,
   «Vs. Hyoga Arc», «Globetrotting Arc»); revísalas si querías otros nombres.

## 10. Seguridad: política de contenido (CSP)

Cada página incluye una `Content-Security-Policy` (en una etiqueta `<meta>`) que le dice al navegador
qué puede cargar. Como todo el sitio es propio, casi todo es `'self'`:

| Directiva | Valor | Efecto |
|---|---|---|
| `script-src` | `'self'` + hash del script del tema | solo corre tu JS y el script del tema (autorizado por su SHA-256 exacto); un script inyectado se bloquea |
| `style-src` | `'self'` | sin estilos en línea |
| `img-src` | `'self' data: https:` | imágenes propias o con URL `https://` (por si usas alojamiento externo) |
| `connect-src` | `'self'` | el JS solo puede pedir datos a tu sitio |
| `font-src` | `'self'` | fuentes propias |
| `object-src`, `base-uri`, `form-action` | `'none'` / `'self'` | cierran vías típicas de inyección |

- **Cuándo está activa:** al generar para publicar (con `SITE_URL`, es decir, en GitHub Actions) o
  con `python generar_sitio.py --csp`. En local queda desactivada a propósito, porque Live Server
  inyecta su propio script para recargar la página y la política lo bloquearía.
- **Cómo se comprobó:** 14 tipos de página (es/en) con tema, menú, modales y orden de capítulos,
  con la política activa: 0 violaciones. Además un script inyectado, un script externo y una petición a
  otro dominio se bloquearon como debe ser. `validar_sitio.py` revisa en cada build que no haya
  estilos en línea, manejadores `onclick=…` ni scripts no autorizados, y que el hash coincida.
- **Si editas `plantillas/_tema-inicial.js`:** el hash se recalcula solo al generar.
- **Si agregas un servicio externo** (analítica, un video incrustado, fuentes de Google…): hay que
  autorizar su dominio en `construir_csp()` de `generar_sitio.py`; si no, el navegador lo bloqueará
  y verás el motivo en la consola.
- **Límite:** GitHub Pages no permite cabeceras HTTP propias, y `frame-ancestors` (impedir que otra
  web te incruste en un marco) solo funciona como cabecera, no en `<meta>`. Cloudflare Pages o
  Netlify sí permiten esas cabeceras si algún día lo necesitas.

## 11. Estructura de carpetas y URLs limpias

```
Dr_STONE_WEB/                 ← proyecto (lo que editas)
├── Data/  assets/  i18n/  plantillas/  configuracion.py  generar_sitio.py …
└── Dr_STONE_FanWEB/          ← SITIO GENERADO (no editar; es lo que se publica)
    ├── index.html            →  tu-sitio/
    ├── Anime/ Manga/ Personajes/ …   →  tu-sitio/Anime/ , tu-sitio/Manga/ …
    ├── en/                   →  versión en inglés
    └── assets/  Data/        →  copia de las del proyecto (el sitio es autosuficiente)
```

- **Direcciones sin `index.html` ni `.html`:** cada página es `carpeta/index.html` y los enlaces
  apuntan a la carpeta (`/Anime/season1/`). Funciona igual en Live Server, GitHub Pages y
  cualquier hosting, sin configurar nada.
- **Se publica la carpeta `Dr_STONE_FanWEB/` entera**, no el proyecto: así la dirección del sitio es
  `https://diegoburgosl.github.io/Dr_STONE_WEB/` (sin el nombre de la carpeta en la URL).
  En el flujo de GitHub Actions: `path: Dr_STONE_FanWEB` en el paso `upload-pages-artifact`.
- **Qué editar:** siempre las fuentes del proyecto (`assets/`, `Data/`, `i18n/`, `plantillas/`).
  Después `python generar_sitio.py`, que las copia al sitio generado.
- **Cambiar el nombre de la carpeta de salida:** `CARPETA_SALIDA` en `configuracion.py`. El
  generador solo borra una carpeta que él mismo creó (lleva una marca interna) y rechaza nombres
  como `assets` o `Data`.
- **Git:** el sitio generado se puede dejar fuera del repositorio (`/Dr_STONE_FanWEB/` en `.gitignore`)
  si lo construye GitHub Actions.
- **Contacto:** `CONTACTO` en `configuracion.py`; un correo se muestra como enlace `mailto:` clicable
  y una URL como enlace normal.
