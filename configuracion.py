"""
configuracion.py — TUS ajustes del sitio. Es el único archivo que debes editar
para configurar el generador; así, cuando te entregue una versión nueva de
generar_sitio.py, tus valores no se pierden.
"""

# URL pública del sitio, SIN barra final. En GitHub Actions se toma de la
# variable de entorno SITE_URL del flujo, que tiene prioridad sobre este valor.
#   Ejemplo: "https://diegoburgosl.github.io/Dr_STONE_WEB"
SITE_URL = "https://diegoburgosl.github.io/Dr_STONE_WEB"

# Contacto para que un titular de derechos pida retirar contenido.
# Correo (se muestra como enlace "mailto:" clicable) o URL.
# Si lo dejas vacío, esa línea no aparece en el aviso legal.
CONTACTO = "diyebu2002@gmail.com"

# Carpeta (dentro del proyecto) donde se genera el sitio COMPLETO y listo para
# publicar: páginas + assets/ + Data/. Se borra y se vuelve a crear en cada
# ejecución, así que no guardes nada propio ahí. Es la carpeta que se publica.
CARPETA_SALIDA = "Dr_STONE_FanWEB"
