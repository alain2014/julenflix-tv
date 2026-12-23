#!/usr/bin/env python3
"""Ordena AllDebrid en peliculas/ y series/ con enlaces simbolicos para Jellyfin."""
import json, os, re, sys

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

def enlazar(destino, objetivo):
    ESPERADOS.add(destino)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if os.path.islink(destino):
        if os.readlink(destino) == objetivo:
            return
        os.unlink(destino)
    if not os.path.exists(destino):
        os.symlink(objetivo, destino)

def enlazar_capitulo(c, nombre, ruta, es_dir):
    num = c["num"]
    temporada, capitulo = int(num[:-2]), int(num[-2:])
    show = limpiar(c["show"])
    carpeta = os.path.join(SERIES, show, f"Season {temporada:02d}")
    base = f"{show} S{temporada:02d}E{capitulo:02d}"
    # Jellyfin lee el numero del nombre del video, asi que se enlaza el video con un nombre SxxEyy
    video = ruta
    if es_dir:
        try:
            videos = [v for v in os.listdir(ruta) if v.lower().endswith(VIDEO)]
        except OSError:
            videos = []
        if len(videos) != 1:
            enlazar(os.path.join(carpeta, base), ruta)
            return
        video = os.path.join(ruta, videos[0])
    ext = os.path.splitext(video)[1].lower()
    resto = re.sub(r"\[?Cap\.?\s*\d{3,4}\]?", "", nombre[len(c["show"]):]).strip(" -")
    enlazar(os.path.join(carpeta, f"{base} - {resto}{ext}" if resto else f"{base}{ext}"), video)

ESTADO = os.path.join(DESTINO, ".rotos.json")
PASADAS_ANTES_DE_BORRAR = 6  # 6 pasadas x 10 min = 1 hora rota antes de quitarla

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
                else:
                    n = antes.get(p, 0) + 1
                    if n >= PASADAS_ANTES_DE_BORRAR:
                        os.unlink(p)
                    else:
                        ahora[p] = n
            if d != raiz and not os.listdir(d):
                os.rmdir(d)
    with open(ESTADO, "w") as f:
        json.dump(ahora, f)

if __name__ == "__main__":
    main()
