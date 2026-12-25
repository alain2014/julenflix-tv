"""Genera el logo de la barra de arriba: monograma y nombre, con sombra para que se lea sobre cualquier fondo.

Uso: python3 branding/logo_barra.py SALIDA
"""
import sys
from pathlib import Path

from PIL import Image, ImageFilter

ESCALA = 4  # píxeles por dp
MARGEN = 6  # dp alrededor, para la sombra
ALTO_MONOGRAMA, ALTO_NOMBRE, HUECO = 24, 13, 9  # dp

logo = Image.open(Path(__file__).parent.parent / "app/src/main/res/drawable-nodpi/app_logo.png")


def pieza(caja, alto):
    img = logo.crop(caja)
    img = img.crop(img.getchannel("A").getbbox())
    alto *= ESCALA
    return img.resize((round(img.width * alto / img.height), alto), Image.LANCZOS)


monograma = pieza((0, 0, 450, logo.height), ALTO_MONOGRAMA)
nombre = pieza((450, 0, logo.width, logo.height), ALTO_NOMBRE)

margen = MARGEN * ESCALA
ancho = monograma.width + HUECO * ESCALA + nombre.width + 2 * margen
alto = monograma.height + 2 * margen
letras = Image.new("RGBA", (ancho, alto))
letras.paste(monograma, (margen, margen))
letras.paste(nombre, (ancho - margen - nombre.width, (alto - nombre.height) // 2))

salida = Image.new("RGBA", letras.size)
for radio, fuerza in ((2.5, 0.75), (0.8, 0.65)):
    sombra = letras.getchannel("A").filter(ImageFilter.GaussianBlur(radio * ESCALA)).point(lambda v: round(v * fuerza))
    capa = Image.new("RGBA", letras.size)
    capa.putalpha(sombra)
    salida.alpha_composite(capa)
salida.alpha_composite(letras)
salida.save(sys.argv[1])
print(f"{ancho / ESCALA} x {alto / ESCALA} dp")
