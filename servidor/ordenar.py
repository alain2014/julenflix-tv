#!/usr/bin/env python3
"""Ordena AllDebrid en peliculas/ y series/ con enlaces simbolicos para Jellyfin."""
import json, os, re, sys, time, urllib.request

ORIGEN = ["/mnt/alldebrid/magnets", "/mnt/alldebrid/links"]
DESTINO = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/jellyfin/biblioteca")
PELIS, SERIES = os.path.join(DESTINO, "peliculas"), os.path.join(DESTINO, "series")

EPISODIO = re.compile(r"^(?P<show>.+?)[ ._\-]+S(?P<s>\d{1,2})[ ._\-]?E(?P<e>\d{1,3})", re.I)
TEMPORADA = re.compile(r"^(?P<show>.+?)[ ._\-]+S(?P<s>\d{1,2})(?=[ ._\-\[]|$)", re.I)
VIDEO = (".mkv", ".mp4", ".avi", ".m4v", ".mov", ".ts", ".wmv")

# Nombres en castellano: "Silo - Temporada 1 [HDTV 720p][Cap.101]" o "Silo [HDTV 720p][Cap.108]"
# Cap.101 = temporada 1, capitulo 01; Cap.1012 = temporada 10, capitulo 12
CAPITULO = re.compile(r"^(?P<show>.+?)\s*(?:-\s*Temporada\s*\d+)?\s*\[.*?Cap\.?\s*(?P<num>\d{3,4})\]", re.I)
TEMPORADA_ES = re.compile(r"^(?P<show>.+?)\s*-?\s*Temporada\s*(?P<s>\d{1,2})(?!\d)", re.I)

PREFIJO = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:www\.\S+?\.(?:org|com|net|to|me|cc|ws)\s*-?\s*)?", re.I)

def limpiar(show):
    s = re.sub(r"[._]+", " ", PREFIJO.sub("", show)).strip(" -")
    m = re.match(r"^(.*?)[ (]*((?:19|20)\d{2})\)?$", s)
    if m and m.group(1):
        s = f"{m.group(1).strip()} ({m.group(2)})"
    return " ".join(w if w.isupper() and len(w) > 1 else w.capitalize() for w in s.split())

ESPERADOS = set()
CAMBIOS = []
NOMBRES = set()

def enlazar(destino, objetivo):
    ESPERADOS.add(destino)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.islink(destino):
        if os.readlink(destino) == objetivo:
            return
        os.unlink(destino)
    if not os.path.exists(destino):
        os.symlink(objetivo, destino)
        CAMBIOS.append(destino)

def enlazar_capitulo(c, nombre, ruta, es_dir):
    num = c["num"]
    temporada, capitulo = int(num[:-2]), int(num[-2:])
    show = limpiar(c["show"])
    carpeta = os.path.join(SERIES, show, f"Season {temporada:02d}")
    base = f"{show} S{temporada:02d}E{capitulo:02d}"
    # Jellyfin lee el numero del nombre del video, asi que se enlaza el video con un nombre SxxEyy
    video = ruta
    if es_dir:
        # Recordar que video hay dentro para no preguntar a AllDebrid en cada pasada
        if ruta in CACHE_VIDEOS:
            videos = CACHE_VIDEOS[ruta]
        else:
            try:
                videos = [v for v in os.listdir(ruta) if v.lower().endswith(VIDEO)]
            except OSError:
                videos = []
            if videos:
                CACHE_VIDEOS[ruta] = videos
        if len(videos) != 1:
            enlazar(os.path.join(carpeta, base), ruta)
            return
        video = os.path.join(ruta, videos[0])
    ext = os.path.splitext(video)[1].lower()
    resto = re.sub(r"\[?Cap\.?\s*\d{3,4}\]?", "", nombre[len(c["show"]):]).strip(" -")
    enlazar(os.path.join(carpeta, f"{base} - {resto}{ext}" if resto else f"{base}{ext}"), video)

ESTADO = os.path.join(DESTINO, ".rotos.json")
SEGUNDOS_ANTES_DE_BORRAR = 3600  # un enlace roto se quita solo si lleva 1 hora roto
CACHE = os.path.join(DESTINO, ".videos.json")
try:
    with open(CACHE) as f:
        CACHE_VIDEOS = json.load(f)
except (OSError, ValueError):
    CACHE_VIDEOS = {}

# Aviso a Jellyfin para que escanee en cuanto haya algo nuevo.
# La clave de API se guarda solo en el portatil, nunca en el repositorio.
JELLYFIN = os.environ.get("JELLYFIN_URL", "http://localhost:8096")
CLAVE = os.path.expanduser("~/jellyfin/.jellyfin_api_key")

def avisar_jellyfin():
    try:
        with open(CLAVE) as f:
            clave = f.read().strip()
    except OSError:
        print("Sin clave de API: Jellyfin vera los cambios en su escaneo programado")
        return
    peticion = urllib.request.Request(f"{JELLYFIN}/Library/Refresh", method="POST",
        headers={"Authorization": f'MediaBrowser Token="{clave}"'})
    try:
        urllib.request.urlopen(peticion, timeout=10)
        print("Jellyfin avisado: escaneando")
    except Exception as e:
        print(f"No se pudo avisar a Jellyfin: {e}")

def origen_ok():
    # Si AllDebrid o el montaje fallan, no tocar nada
    if not os.path.ismount("/mnt/alldebrid"):
        return False
    try:
        return sum(len(os.listdir(c)) for c in ORIGEN) > 0
    except OSError:
        return False

def main():
    if not origen_ok():
        print("AllDebrid no disponible: no se cambia nada")
        return
    for carpeta in ORIGEN:
        for nombre in sorted(os.listdir(carpeta)):
            NOMBRES.add(nombre)
            ruta = os.path.join(carpeta, nombre)
            es_dir = os.path.isdir(ruta)
            if not es_dir and not nombre.lower().endswith(VIDEO):
                continue
            c = CAPITULO.match(nombre)
            if c:
                enlazar_capitulo(c, nombre, ruta, es_dir)
                continue
            m = EPISODIO.match(nombre) or (es_dir and (TEMPORADA.match(nombre) or TEMPORADA_ES.match(nombre)))
            if m:
                temp = f"Season {int(m['s']):02d}"
                enlazar(os.path.join(SERIES, limpiar(m["show"]), temp, nombre), ruta)
            else:
                enlazar(os.path.join(PELIS, nombre), ruta)
    # Quitar enlaces rotos solo si siguen rotos durante varias pasadas seguidas
    try:
        with open(ESTADO) as f:
            antes = json.load(f)
    except (OSError, ValueError):
        antes = {}
    ahora = {}
    for raiz in (PELIS, SERIES):
        for d, subdirs, ficheros in os.walk(raiz, topdown=False):
            for f in ficheros + subdirs:
                p = os.path.join(d, f)
                if not os.path.islink(p) or p in ESPERADOS:
                    continue
                if os.path.exists(p):
                    os.unlink(p)  # el archivo sigue en AllDebrid pero ahora va en otra carpeta
                    CAMBIOS.append(p)
                else:
                    desde = antes.get(p, time.time())
                    if desde < 1e9:  # formato antiguo (contador de pasadas)
                        desde = time.time()
                    if time.time() - desde >= SEGUNDOS_ANTES_DE_BORRAR:
                        os.unlink(p)
                        CAMBIOS.append(p)
                    else:
                        ahora[p] = desde
            if d != raiz and not os.listdir(d):
                os.rmdir(d)
    with open(ESTADO, "w") as f:
        json.dump(ahora, f)
    vivos = {r: v for r, v in CACHE_VIDEOS.items() if os.path.dirname(r) in ORIGEN and os.path.basename(r) in NOMBRES}
    with open(CACHE, "w") as f:
        json.dump(vivos, f)
    if CAMBIOS:
        print(f"{len(CAMBIOS)} cambios")
        avisar_jellyfin()

def poner_edades():
    # Opcional: solo si edad.py esta en la misma carpeta
    try:
        import edad
    except ImportError:
        return
    try:
        edad.automatico()
    except Exception as e:
        print(f"No se pudieron poner las edades: {e}")

if __name__ == "__main__":
    main()
    poner_edades()
