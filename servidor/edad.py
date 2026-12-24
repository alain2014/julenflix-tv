#!/usr/bin/env python3
"""Clasificacion por edades en Jellyfin, para que los perfiles de los ninos vean lo que toca.

  edad                      lista las pelis y series sin edad (los ninos no las ven)
  edad marsupilami 7        pone la edad: 0 (todos los publicos), 7, 12, 16 o 18
"""
import json, os, sys, unicodedata, urllib.error, urllib.request

JELLYFIN = os.environ.get("JELLYFIN_URL", "http://localhost:8096")
CLAVE = os.path.expanduser("~/jellyfin/.jellyfin_api_key")
EDADES = {"0": "ES-A", "7": "ES-7", "12": "ES-12", "16": "ES-16", "18": "ES-18"}

def api(ruta, datos=None):
    with open(CLAVE) as f:
        clave = f.read().strip()
    peticion = urllib.request.Request(JELLYFIN + ruta, data=None if datos is None else json.dumps(datos).encode(),
        headers={"Authorization": f'MediaBrowser Token="{clave}"', "Content-Type": "application/json"})
    cuerpo = urllib.request.urlopen(peticion, timeout=60).read()
    return json.loads(cuerpo) if cuerpo else None

def simple(texto):
    # Sin acentos ni mayusculas, para buscar "mision" y encontrar "Misión"
    sin_acentos = unicodedata.normalize("NFD", texto)
    return "".join(c for c in sin_acentos if not unicodedata.combining(c)).lower()

def titulo(i):
    return f"{i['Name']} ({i.get('ProductionYear', '?')})"

def listar(items):
    sin_edad = [i for i in items if not i.get("OfficialRating")]
    if not sin_edad:
        print("Todo tiene edad.")
        return
    print("Sin edad:")
    for i in sin_edad:
        print("  " + titulo(i))
    print("\nPara ponerla: edad parte-del-titulo 7   (0, 7, 12, 16 o 18)")

def poner(items, buscado, edad):
    coinciden = [i for i in items if simple(buscado) in simple(i["Name"])]
    # Si el titulo es exacto, vale aunque otras lo contengan ("Aladdin" y "Aladdin 2")
    exactas = [i for i in coinciden if simple(i["Name"]) == simple(buscado)]
    if len(exactas) == 1:
        coinciden = exactas
    if len(coinciden) != 1:
        print("No encuentro ninguna con ese nombre." if not coinciden else "Hay varias, escribe mas del titulo:")
        for i in coinciden:
            print("  " + titulo(i))
        sys.exit(1)
    item = coinciden[0]
    usuarios = api("/Users")
    admin = next(u["Id"] for u in usuarios if u["Policy"]["IsAdministrator"])
    # Jellyfin guarda la ficha entera, asi que se lee completa y solo se cambia la edad
    ficha = api(f"/Items/{item['Id']}?userId={admin}")
    ficha["OfficialRating"] = EDADES[edad]
    ficha["LockedFields"] = sorted(set(ficha.get("LockedFields") or []) | {"OfficialRating"})
    api(f"/Items/{item['Id']}", ficha)
    ven = [u["Name"] for u in usuarios if api(f"/Items?userId={u['Id']}&ids={item['Id']}")["Items"]]
    print(f"{titulo(item)}: {item.get('OfficialRating') or 'sin edad'} -> {EDADES[edad]}")
    print("La ven: " + ", ".join(ven))

def main():
    args = sys.argv[1:]
    if args and (len(args) < 2 or args[-1] not in EDADES):
        print(__doc__.strip())
        sys.exit(1)
    try:
        items = api("/Items?recursive=true&includeItemTypes=Movie,Series&sortBy=SortName")["Items"]
        if args:
            poner(items, " ".join(args[:-1]), args[-1])
        else:
            listar(items)
    except (OSError, urllib.error.URLError) as e:
        sys.exit(f"No se pudo hablar con Jellyfin: {e}")

if __name__ == "__main__":
    main()
