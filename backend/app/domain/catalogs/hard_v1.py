"""Catalogo inmutable `hard-v1`: piezas propias del nivel Dificil.

Solo anade a `easy_v1` y `medium_v1` lo que Dificil necesita: plantillas de evidencia
exculpatoria indirecta (el sujeto se identifica solo por su oficio) y plantillas de coartada
con acompanante. Todo lo demas (escenarios, nombres, metodos, motivos, secretos y
distractoras) se reutiliza de `easy_v1` y `medium_v1`, que no se modifican.

Marcadores de las exculpatorias por oficio: `{role}` (con articulo), `{place}` o `{of_place}`,
`{start}` y `{end}`; nunca `{suspect}`. Las coartadas con acompanante usan los marcadores de
las coartadas de `easy_v1` mas `{companion}` (nombre publico completo).
"""

from __future__ import annotations

from app.domain.catalogs.easy_v1 import TextTemplate

CATALOG_VERSION = "hard-v1"

EXCULPATORY_ROLE_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "exculpatory_role_log",
        "El registro {of_place} confirma que {role} permaneció en ese lugar entre las {start} "
        "y las {end}.",
    ),
    TextTemplate(
        "exculpatory_role_witness",
        "Varias personas vieron que {role} estuvo en {place} de forma continua entre las "
        "{start} y las {end}.",
    ),
    TextTemplate(
        "exculpatory_role_roster",
        "Según el parte de servicio {of_place}, {role} no se movió de allí entre las {start} "
        "y las {end}.",
    ),
)

COMPANION_ALIBI_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "alibi_with_stayed",
        "Estuve en {place} con {companion} entre las {start} y las {end}, sin moverme de allí.",
    ),
    TextTemplate(
        "alibi_with_working",
        "Me encontraba en {place} con {companion}, ocupándome de mis tareas entre las {start} "
        "y las {end}.",
    ),
    TextTemplate(
        "alibi_with_resting",
        "Pasé ese rato en {place} con {companion}, {calm}, entre las {start} y las {end}.",
    ),
)
