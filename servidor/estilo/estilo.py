#!/usr/bin/env python3
"""Pone a Jellyfin el estilo de Julenflix & Nahia. Se puede repetir sin problema.

  python3 estilo.py                 todo
  python3 estilo.py filas           orden de las filas de inicio de todos los perfiles
  python3 estilo.py portadas        portadas de Peliculas, Series y Colecciones
  python3 estilo.py web             colores y logo de la web
  python3 estilo.py deshacer        quita las portadas, el estilo de la web y el orden de las filas
"""
import base64, json, os, sys, urllib.error, urllib.parse, urllib.request

JELLYFIN = os.environ.get("JELLYFIN_URL", "http://localhost:8096")
CLAVE = os.path.expanduser(os.environ.get("JELLYFIN_CLAVE", "~/jellyfin/.jellyfin_api_key"))
AQUI = os.path.dirname(os.path.abspath(__file__))

# Orden de las filas. La app de la tele pone siempre la peli destacada encima.
FILAS = ["resume", "nextup", "latestmedia", "smalllibrarytiles"]  # seguir viendo, a continuacion, novedades, bibliotecas
# Para que un perfil tenga otro orden: {"Nahia": ["resume", "smalllibrarytiles", "nextup", "latestmedia"]}
FILAS_POR_PERFIL = {}
HUECOS = 10  # la app de la tele lee homesection0 a homesection9

PORTADAS = {"movies": "peliculas.jpg", "tvshows": "series.jpg", "boxsets": "colecciones.jpg"}
INICIO, FIN = "/* julenflix: inicio */", "/* julenflix: fin */"

def api(ruta, datos=None, tipo="application/json", metodo=None):
    with open(CLAVE) as f:
        clave = f.read().strip()
    if datos is not None and not isinstance(datos, bytes):
        datos = json.dumps(datos).encode()
    peticion = urllib.request.Request(JELLYFIN + ruta, data=datos, method=metodo,
        headers={"Authorization": f'MediaBrowser Token="{clave}"', "Content-Type": tipo})
    cuerpo = urllib.request.urlopen(peticion, timeout=60).read()
    return json.loads(cuerpo) if cuerpo else None

def leer(nombre):
    with open(os.path.join(AQUI, nombre), "rb") as f:
        return f.read()

def filas(quitar=False):
    for usuario in api("/Users"):
        nombre = usuario["Name"]
        ruta = f"/DisplayPreferences/usersettings?userId={usuario['Id']}&client=emby"
        # Se guarda la ficha entera, asi que se lee completa y solo se cambian las filas
        ficha = api(ruta)
        orden = [] if quitar else FILAS_POR_PERFIL.get(nombre, FILAS)
        for n in range(HUECOS):
            ficha["CustomPrefs"].pop(f"homesection{n}", None)
            if not quitar:
                ficha["CustomPrefs"][f"homesection{n}"] = orden[n] if n < len(orden) else "none"
        api(ruta, ficha)
        print(f"  Filas de inicio de {nombre}: {'las de Jellyfin' if quitar else 'hecho'}")

def portadas(quitar=False):
    for biblioteca in api("/Library/MediaFolders")["Items"]:
        archivo = PORTADAS.get(biblioteca.get("CollectionType"))
        if not archivo:
            continue
        ruta = f"/Items/{biblioteca['Id']}/Images/Primary"
        if not quitar:
            api(ruta, base64.b64encode(leer(archivo)), "image/jpeg")
        elif "Primary" in (biblioteca.get("ImageTags") or {}):
            api(ruta, metodo="DELETE")
        print(f"  Portada de {biblioteca['Name']}: {'quitada' if quitar else 'hecho'}")

def web(quitar=False):
    marca = api("/System/Configuration/branding")
    css = marca.get("CustomCss") or ""
    # Si ya habia CSS propio se respeta: solo se cambia lo que va entre las dos marcas
    if INICIO in css and FIN in css:
        css = css[:css.index(INICIO)] + css[css.index(FIN) + len(FIN):]
    css = css.strip()
    if not quitar:
        logo = "data:image/svg+xml;base64," + base64.b64encode(leer("logo.svg")).decode()
        nuestro = leer("web.css").decode().replace('url("LOGO")', f'url("{logo}")')
        css = f"{css}\n{INICIO}\n{nuestro}{FIN}".strip()
    marca["CustomCss"] = css
    api("/System/Configuration/branding", marca)
    print(f"  Web: {'como venia' if quitar else 'hecho'}")

PARTES = {"filas": filas, "portadas": portadas, "web": web}

def main():
    pedido = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if pedido not in (*PARTES, "todo", "deshacer"):
        sys.exit(__doc__)
    try:
        for nombre, parte in PARTES.items():
            if pedido in ("todo", "deshacer", nombre):
                parte(quitar=pedido == "deshacer")
    except FileNotFoundError as e:
        sys.exit(f"Falta el archivo {e.filename}")
    except urllib.error.HTTPError as e:
        sys.exit(f"Jellyfin ha respondido {e.code} en {urllib.parse.urlparse(e.url).path}")
    except urllib.error.URLError as e:
        sys.exit(f"Jellyfin no responde en {JELLYFIN}: {e.reason}")

if __name__ == "__main__":
    main()
