"""Lo básico para salir en Google y verse bien al compartir el enlace por WhatsApp."""

from chequeo_web.modelos import Categoria, Estado, Hallazgo
from chequeo_web.pagina import Pagina

C = Categoria.BUSCADORES


def _meta(p: Pagina, **atributo: str) -> str:
    etiqueta = p.soup.find("meta", attrs=atributo)
    return (etiqueta.get("content") or "").strip() if etiqueta else ""


def _revisar_titulo(p: Pagina) -> Hallazgo:
    titulo = p.soup.title.get_text(strip=True) if p.soup.title else ""
    if not titulo:
        return Hallazgo(
            "titulo", C, Estado.FALLA, 0, 3,
            "La página no tiene título",
            "El título es el texto azul que aparece en Google y el nombre de la pestaña.",
            "Pon un título con tu negocio, qué haces y dónde: «Panadería Sol · Pan artesanal "
            "en Cayma».",
        )  # fmt: skip
    if not 10 <= len(titulo) <= 65:
        return Hallazgo(
            "titulo", C, Estado.AVISO, 2, 3,
            f"El título tiene {len(titulo)} caracteres: «{titulo[:70]}»",
            "Google corta los títulos largos, y uno muy corto no dice qué ofreces.",
            "Usa entre 10 y 65 caracteres: nombre, qué haces y tu distrito.",
        )  # fmt: skip
    return Hallazgo("titulo", C, Estado.OK, 3, 3, f"Título claro: «{titulo}»")


def _revisar_descripcion(p: Pagina) -> Hallazgo:
    descripcion = _meta(p, name="description")
    if not descripcion:
        return Hallazgo(
            "descripcion", C, Estado.FALLA, 0, 3,
            "Falta la descripción para Google",
            "Sin ella, Google elige cualquier texto de tu página para mostrar debajo del título.",
            "Escribe una descripción de 1 o 2 frases (50 a 160 caracteres) que invite a entrar.",
        )  # fmt: skip
    if not 50 <= len(descripcion) <= 160:
        return Hallazgo(
            "descripcion", C, Estado.AVISO, 2, 3,
            f"La descripción para Google tiene {len(descripcion)} caracteres",
            "Lo ideal es entre 50 y 160: lo justo para convencer sin que la corten.",
            "Ajusta la descripción a 1 o 2 frases.",
        )  # fmt: skip
    return Hallazgo("descripcion", C, Estado.OK, 3, 3, "Tiene descripción para Google")


def _revisar_h1(p: Pagina) -> Hallazgo:
    if p.soup.find("h1"):
        return Hallazgo("encabezado", C, Estado.OK, 2, 2, "Tiene un encabezado principal")
    return Hallazgo(
        "encabezado", C, Estado.AVISO, 0, 2,
        "No hay un encabezado principal (H1)",
        "Google usa el encabezado principal para entender de qué trata la página.",
        "Marca como encabezado principal la frase que dice qué ofreces.",
    )  # fmt: skip


def _revisar_vista_previa(p: Pagina) -> Hallazgo:
    titulo = _meta(p, property="og:title")
    imagen = _meta(p, property="og:image")
    if titulo and imagen:
        return Hallazgo(
            "vista_previa", C, Estado.OK, 4, 4,
            "Al compartir tu enlace por WhatsApp o Facebook se ve con imagen y título",
        )  # fmt: skip
    parcial = bool(titulo or imagen)
    return Hallazgo(
        "vista_previa", C, Estado.AVISO if parcial else Estado.FALLA, 2 if parcial else 0, 4,
        "Al compartir tu enlace por WhatsApp no se ve una vista previa completa",
        "Un enlace con foto y título recibe muchos más clics que un enlace pelado.",
        "Agrega las etiquetas Open Graph (og:title, og:description y og:image con una foto "
        "de tu negocio).",
    )  # fmt: skip


def _revisar_imagenes(p: Pagina) -> Hallazgo:
    imagenes = p.soup.find_all("img")
    if not imagenes:
        return Hallazgo("imagenes_alt", C, Estado.OMITIDO, 0, 2, "La página no tiene imágenes")
    sin_texto = sum(1 for i in imagenes if not (i.get("alt") or "").strip())
    if sin_texto / len(imagenes) <= 0.2:
        return Hallazgo("imagenes_alt", C, Estado.OK, 2, 2, "Las imágenes están descritas")
    return Hallazgo(
        "imagenes_alt", C, Estado.AVISO, 1 if sin_texto < len(imagenes) else 0, 2,
        f"{sin_texto} de {len(imagenes)} imágenes no tienen descripción",
        "Google no «ve» las fotos: las entiende por su descripción. También las usan "
        "personas con discapacidad visual.",
        "Agrega a cada foto un texto alternativo que diga qué muestra.",
    )  # fmt: skip


def _revisar_idioma(p: Pagina) -> Hallazgo:
    html = p.soup.find("html")
    if html and (html.get("lang") or "").strip():
        return Hallazgo("idioma", C, Estado.OK, 1, 1, "El idioma de la página está declarado")
    return Hallazgo(
        "idioma", C, Estado.AVISO, 0, 1,
        "La página no declara su idioma",
        "El navegador puede ofrecer traducirla al cliente sin necesidad.",
        'Declara el idioma español (lang="es") en la página.',
    )  # fmt: skip


def revisar_buscadores(p: Pagina) -> list[Hallazgo]:
    return [
        _revisar_titulo(p),
        _revisar_descripcion(p),
        _revisar_h1(p),
        _revisar_vista_previa(p),
        _revisar_imagenes(p),
        _revisar_idioma(p),
    ]
