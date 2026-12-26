#!/usr/bin/env python3
"""Ordena AllDebrid en peliculas/ y series/ con enlaces simbolicos para Jellyfin."""
import fcntl, json, os, re, subprocess, sys, time, urllib.error, urllib.request

ORIGEN = ["/mnt/alldebrid/magnets", "/mnt/alldebrid/links"]
DESTINO = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/jellyfin/biblioteca")
PELIS, SERIES = os.path.join(DESTINO, "peliculas"), os.path.join(DESTINO, "series")

EPISODIO = re.compile(r"^(?P<show>.+?)[ ._\-]+S(?P<s>\d{1,2})[ ._\-]?E(?P<e>\d{1,3})", re.I)
TEMPORADA = re.compile(r"^(?P<show>.+?)[ ._\-]+S(?P<s>\d{1,2})(?=[ ._\-\[]|$)", re.I)
VIDEO = (".mkv", ".mp4", ".avi", ".m4v", ".mov", ".ts", ".wmv")

# Nombres en castellano: "Silo - Temporada 1 [HDTV 720p][Cap.101]" o "Silo [HDTV 720p][Cap.108]"
# Cap.101 = temporada 1, capitulo 01; Cap.1012 = temporada 10, capitulo 12; Cap.101_103 = capitulos 01 a 03
CAPITULO = re.compile(r"^(?P<show>.+?)\s*(?:-\s*Temporada\s*\d+)?\s*\[.*?Cap\.?\s*(?P<num>\d{3,4})(?:[_\-](?P<fin>\d{3,4}))?\]", re.I)
# "Los Serrano 1x05" y "El Internado T01E05"
OTRO_CAPITULO = re.compile(r"^(?P<show>.+?)[ ._\-]+T?(?P<s>\d{1,2})(?:[ ._\-]?E|x)(?P<e>\d{2,3})(?!\d)", re.I)
TEMPORADA_ES = re.compile(r"^(?P<show>.+?)\s*-?\s*Temporada\s*(?P<s>\d{1,2})(?!\d)", re.I)

# Packs con varias temporadas en un solo torrent: la temporada se saca de cada video, no del nombre del pack
SUBTITULOS = (".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt")
EN_VIDEO = [
    re.compile(r"(?<![a-z0-9])[ST](?P<s>\d{1,2})[ ._\-]*E(?P<e>\d{1,3})(?!\d)", re.I),
    re.compile(r"(?<!\d)(?P<s>\d{1,2})x(?P<e>\d{2,3})(?!\d)", re.I),
    re.compile(r"Cap(?:[ií]tulo)?[ ._]*(?P<s>\d{1,2})(?P<e>\d{2})(?!\d)", re.I),
]
EN_CARPETA = [
    re.compile(r"(?<![a-z])(?:temporada|season|temp|[st])[ ._\-]*(?P<s>\d{1,2})(?!\d)", re.I),
    re.compile(r"(?<!\d)(?P<s>\d{1,2})[ ._]*(?:ª|º|a|o)?[ ._]*(?:temporada|season)", re.I),
]
NUMERO = re.compile(r"(?:^|cap(?:[ií]tulo)?[ ._]*|episodio[ ._]*|ep?[ ._]*)(?P<n>\d{1,4})(?!\d)", re.I)
FIN_TITULO = re.compile(r"[ ._\-]*(?:[\[(](?!(?:19|20)\d{2}\))|\b(?:temporadas?|seasons?|(?:la[ ._])?serie[ ._]+completa|complet[ae]|[ST]\d{1,2})(?![a-z])).*$", re.I)

PREFIJO = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:www\.\S+?\.(?:org|com|net|to|me|cc|ws)\s*-?\s*)?", re.I)

def leer(fichero):
    try:
        with open(fichero) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def guardar(fichero, datos):
    with open(fichero + ".tmp", "w") as f:
        json.dump(datos, f)
    os.replace(fichero + ".tmp", fichero)

def limpiar(show):
    s = re.sub(r"[._]+", " ", PREFIJO.sub("", show)).strip(" -")
    m = re.match(r"^(.*?)[ (]*((?:19|20)\d{2})\)?$", s)
    if m and m.group(1):
        s = f"{m.group(1).strip()} ({m.group(2)})"
    return " ".join(w if w.isupper() and len(w) > 1 else w.capitalize() for w in s.split())

ESPERADOS = set()
OBJETIVOS = set()
CAMBIOS = []
NOMBRES = set()

def enlazar(destino, objetivo):
    if destino in ESPERADOS:
        return  # dos archivos con el mismo nombre: se queda el primero, para que no se turnen en cada pasada
    ESPERADOS.add(destino)
    OBJETIVOS.add(objetivo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.islink(destino):
        if os.readlink(destino) == objetivo:
            return
        os.unlink(destino)
    if not os.path.exists(destino):
        os.symlink(objetivo, destino)
        CAMBIOS.append(destino)

def video_de(ruta, es_dir):
    """El video de un torrent de un solo capitulo, o None si la carpeta trae varios o no se puede leer."""
    if not es_dir:
        return ruta
    # Recordar que video hay dentro para no preguntar a AllDebrid en cada pasada
    videos = CACHE_VIDEOS.get(ruta)
    if not videos:
        try:
            videos = [v for v in os.listdir(ruta) if v.lower().endswith(VIDEO)]
        except OSError:
            videos = []
        if videos:
            CACHE_VIDEOS[ruta] = videos
    return os.path.join(ruta, videos[0]) if len(videos) == 1 else None

def enlazar_capitulo(show, temporada, capitulos, resto, ruta, es_dir):
    # Jellyfin lee el numero del nombre del video, asi que se enlaza el video con un nombre SxxEyy
    carpeta = os.path.join(SERIES, show, f"Season {temporada:02d}")
    base = f"{show} S{temporada:02d}" + "-".join(f"E{c:02d}" for c in capitulos)
    video = video_de(ruta, es_dir)
    if not video:
        enlazar(os.path.join(carpeta, base), ruta)
        return
    ext = os.path.splitext(video)[1].lower()
    enlazar(os.path.join(carpeta, f"{base} - {resto}{ext}" if resto else f"{base}{ext}"), video)

CALIDAD = re.compile(r"[ ._\-]+(?:\d{3,4}p|4k|uhd|hdtv|web|blu-?ray|bdrip|dvdrip|castellano|espa[ñn]ol|spanish|dual)(?![a-z]).*$", re.I)

def ficheros_de(ruta):
    """Videos y subtitulos de una carpeta, a cualquier nivel. Se recuerda para no preguntar a AllDebrid en cada pasada."""
    if ruta in CACHE_PACKS:
        return CACHE_PACKS[ruta]
    def fallo(e):
        raise e
    try:
        lista = sorted(os.path.relpath(os.path.join(d, f), ruta)
                       for d, _, ficheros in os.walk(ruta, onerror=fallo) for f in ficheros
                       if f.lower().endswith(VIDEO + SUBTITULOS))
    except OSError:
        return []
    if lista:
        CACHE_PACKS[ruta] = lista
    return lista

def temporada_y_capitulo(rel):
    *carpetas, fichero = rel.split(os.sep)
    nombre = os.path.splitext(fichero)[0]
    for patron in EN_VIDEO:
        m = patron.search(nombre)
        if m:
            return int(m["s"]), int(m["e"])
    # Sin temporada en el video: la de la subcarpeta mas cercana
    for carpeta in reversed(carpetas):
        for patron in EN_CARPETA:
            t = patron.search(carpeta)
            if t:
                temporada = int(t["s"])
                n = NUMERO.search(nombre)
                return temporada, int(n["n"]) if n else None
    return None, None

def enlazar_pack(nombre, ruta, m, vale_una=False):
    """Reparte por temporadas un torrent que trae varias (o, si vale_una, varios capitulos de una sola). Devuelve False si no es el caso."""
    ficheros = ficheros_de(ruta)
    videos = {f: temporada_y_capitulo(f) for f in ficheros if f.lower().endswith(VIDEO)}
    capitulos = {(t, e) for t, e in videos.values() if t and e is not None}
    una = len({t for t, _ in capitulos}) < 2
    if una and not (vale_una and len(capitulos) > 1):
        return False
    if una and not m:
        nombre = CALIDAD.sub("", nombre)
    show = limpiar(m["show"] if m else FIN_TITULO.sub("", PREFIJO.sub("", nombre))) or limpiar(nombre)
    for rel, (temporada, capitulo) in videos.items():
        # Lo que no se reconoce va a Especiales, para que no desaparezca
        carpeta = os.path.join(SERIES, show, f"Season {temporada or 0:02d}")
        tronco, ext = os.path.splitext(rel)
        base = os.path.basename(tronco)
        if temporada is not None and capitulo is not None:
            base = f"{show} S{temporada:02d}E{capitulo:02d} - {base}"
        enlazar(os.path.join(carpeta, base + ext.lower()), os.path.join(ruta, rel))
        for sub in ficheros:
            if sub.lower().endswith(SUBTITULOS) and sub.startswith(tronco + "."):
                enlazar(os.path.join(carpeta, base + sub[len(tronco):]), os.path.join(ruta, sub))
    return True

ESTADO = os.path.join(DESTINO, ".rotos.json")
SEGUNDOS_ANTES_DE_BORRAR = 3600
CACHE = os.path.join(DESTINO, ".videos.json")
CACHE_VIDEOS = leer(CACHE)

PACKS = os.path.join(DESTINO, ".packs.json")
CACHE_PACKS = leer(PACKS)

# Jellyfin escanea solo cuando lo pide este script: si algo ha cambiado y, si no, cada media hora.
# Si escanea sin ver AllDebrid, borra las fichas y con ellas las correcciones hechas a mano.
# La clave de API se guarda solo en el portatil, nunca en el repositorio.
JELLYFIN = os.environ.get("JELLYFIN_URL", "http://localhost:8096")
CLAVE = os.path.expanduser("~/jellyfin/.jellyfin_api_key")
CONTENEDOR = "jellyfin"
ESCANEO = os.path.join(DESTINO, ".escaneo.json")
SEGUNDOS_ENTRE_ESCANEOS = 1800
SEGUNDOS_ENTRE_REINICIOS = 600

def api(ruta, metodo="GET"):
    with open(CLAVE) as f:
        clave = f.read().strip()
    peticion = urllib.request.Request(JELLYFIN + ruta, method=metodo, headers={"Authorization": f'MediaBrowser Token="{clave}"'})
    cuerpo = urllib.request.urlopen(peticion, timeout=30).read()
    return json.loads(cuerpo) if cuerpo else None

def jellyfin_ve_alldebrid():
    try:
        return bool(api(f"/Environment/DirectoryContents?path={ORIGEN[0]}&includeFiles=true&includeDirectories=true"))
    except urllib.error.HTTPError as e:
        if e.code in (404, 500):
            return False
        raise

def pedir_escaneo():
    """Avisa a Jellyfin si toca. Lo que no se pueda pedir ahora queda pendiente para la siguiente pasada."""
    estado = leer(ESCANEO)
    estado["pendiente"] = bool(CAMBIOS) or estado.get("pendiente", False)
    try:
        ve = jellyfin_ve_alldebrid()
        estado["sin_ver"] = 0 if ve else estado.get("sin_ver", 0) + 1
        if not ve:
            # Pasa cuando rclone se reinicia: el contenedor se queda con el montaje antiguo hasta que se reinicia.
            # Se espera a la segunda pasada seguida, por si solo ha sido un corte de un momento.
            estado["pendiente"] = True
            if estado["sin_ver"] >= 2 and time.time() - estado.get("reinicio", 0) >= SEGUNDOS_ENTRE_REINICIOS:
                print("Jellyfin no ve AllDebrid: se reinicia el contenedor")
                estado["reinicio"] = time.time()
                subprocess.run(["docker", "restart", CONTENEDOR], check=True, timeout=120, stdout=subprocess.DEVNULL)
        elif estado["pendiente"] or time.time() - estado.get("ultimo", 0) >= SEGUNDOS_ENTRE_ESCANEOS:
            api("/Library/Refresh", "POST")
            if estado["pendiente"]:
                print("Jellyfin avisado: escaneando")
            estado.update(pendiente=False, ultimo=time.time())
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"No se pudo avisar a Jellyfin, se reintenta en la siguiente pasada: {e}")
    guardar(ESCANEO, estado)

def origen_ok():
    # Si AllDebrid o el montaje fallan, no tocar nada
    if not os.path.ismount("/mnt/alldebrid"):
        return False
    try:
        # Si la carpeta de torrents sale vacia es que AllDebrid falla, no que se haya borrado todo
        torrents, _ = [os.listdir(c) for c in ORIGEN]
        return bool(torrents)
    except OSError:
        return False

def recolocado(objetivo):
    """Si en esta pasada se ha enlazado en otro sitio el mismo archivo, la carpeta que lo contiene o algo de dentro."""
    return any(o == objetivo or o.startswith(objetivo + "/") or objetivo.startswith(o + "/") for o in OBJETIVOS)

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
                if es_dir and c["fin"] and enlazar_pack(nombre, ruta, c, vale_una=True):
                    continue
                temporada, primero, ultimo = int(c["num"][:-2]), int(c["num"][-2:]), int((c["fin"] or c["num"])[-2:])
                resto = re.sub(r"\[?Cap\.?\s*\d{3,4}(?:[_\-]\d{3,4})?\]?", "", nombre[len(c["show"]):]).strip(" -")
                enlazar_capitulo(limpiar(c["show"]), temporada, sorted({primero, ultimo}), resto, ruta, es_dir)
                continue
            m = EPISODIO.match(nombre) or (es_dir and (TEMPORADA.match(nombre) or TEMPORADA_ES.match(nombre)))
            if es_dir and enlazar_pack(nombre, ruta, m, vale_una=not m):
                continue
            o = OTRO_CAPITULO.match(nombre)
            if m:
                temp = f"Season {int(m['s']):02d}"
                enlazar(os.path.join(SERIES, limpiar(m["show"]), temp, nombre), ruta)
            elif o:
                resto = (nombre if es_dir else os.path.splitext(nombre)[0])[o.end():].strip(" ._-")
                enlazar_capitulo(limpiar(o["show"]), int(o["s"]), [int(o["e"])], resto, ruta, es_dir)
            else:
                enlazar(os.path.join(PELIS, nombre), ruta)
    # El resto de enlaces solo se quita si AllDebrid lleva una hora sin dar el archivo
    antes = leer(ESTADO)
    ahora = {}
    for raiz in (PELIS, SERIES):
        for d, subdirs, ficheros in os.walk(raiz, topdown=False):
            for f in ficheros + subdirs:
                p = os.path.join(d, f)
                if not os.path.islink(p) or p in ESPERADOS:
                    continue
                if recolocado(os.readlink(p)):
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
    guardar(ESTADO, ahora)
    for fichero, cache in ((CACHE, CACHE_VIDEOS), (PACKS, CACHE_PACKS)):
        vivos = {r: v for r, v in cache.items() if os.path.dirname(r) in ORIGEN and os.path.basename(r) in NOMBRES}
        guardar(fichero, vivos)
    if CAMBIOS:
        print(f"{len(CAMBIOS)} cambios")
    if os.path.exists(CLAVE):
        pedir_escaneo()
    elif CAMBIOS:
        print("Sin clave de API: Jellyfin vera los cambios en su escaneo programado")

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
    os.makedirs(DESTINO, exist_ok=True)
    with open(os.path.join(DESTINO, ".ordenar.lock"), "w") as cerrojo:
        fcntl.flock(cerrojo, fcntl.LOCK_EX)  # por si se lanza a mano mientras pasa el temporizador
        main()
    poner_edades()
