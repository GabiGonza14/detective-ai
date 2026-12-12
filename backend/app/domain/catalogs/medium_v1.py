"""Catalogo inmutable `medium-v1`: piezas propias del nivel Medio.

Solo anade a `easy_v1` lo que Medio necesita: plantillas de evidencias distractoras y
secretos adicionales. Escenarios, nombres, metodos, motivos y plantillas de evidencia y de
coartada se reutilizan de `easy_v1`, que no se modifica.

Marcadores de las distractoras: `{suspect}` y `{place}` (lugar con articulo). Los secretos
no llevan marcadores. Medio sortea sus secretos de `easy_v1.SECRET_TEMPLATES` mas
`EXTRA_SECRET_TEMPLATES` (8 plantillas).
"""

from __future__ import annotations

from app.domain.catalogs.easy_v1 import TextTemplate

CATALOG_VERSION = "medium-v1"

DISTRACTOR_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "distractor_notice",
        "En {place} cuelga un aviso firmado por {suspect} que pide mantener el orden.",
    ),
    TextTemplate(
        "distractor_shift_roster",
        "En {place} hay un cuadrante de turnos de la próxima semana con el nombre de {suspect}.",
    ),
    TextTemplate(
        "distractor_birthday_card",
        "En {place} hay una tarjeta de felicitación para {suspect}, firmada por varios colegas.",
    ),
    TextTemplate(
        "distractor_poetry_book",
        "En {place} hay un libro de poesía con una dedicatoria dirigida a {suspect}.",
    ),
    TextTemplate(
        "distractor_plant",
        "En {place} hay una planta con una etiqueta que indica que la cuida {suspect}.",
    ),
)

EXTRA_SECRET_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "secret_undeclared_absence",
        "Cobró horas extra que nunca trabajó y teme que lo descubran.",
    ),
    TextTemplate(
        "secret_false_reference",
        "Falsificó una referencia en su currículum para conseguir su puesto.",
    ),
    TextTemplate(
        "secret_private_business",
        "Tiene un negocio particular que no ha declarado a sus superiores.",
    ),
    TextTemplate(
        "secret_fake_certificate",
        "Presentó un certificado de formación falso y teme que se descubra.",
    ),
)
