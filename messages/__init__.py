# messages/__init__.py
# Paquet R12 — templates de messages (pilote BR-S-9 / G1.01 / G1.07).
#
# API canonique unique (guide §9.2) : TemplateRegistry.render(template_id, values).
# Aucune seconde API de rendu ; aucun I/O, réseau ou moteur externe à l'import.

from messages.message_templates import (
    LEGACY_BR_S9_TEMPLATE_ID,
    LEGACY_G1_01_TEMPLATE_ID,
    LEGACY_G1_07_TEMPLATE_ID,
    MESSAGE_TYPES,
    PILOT_REGISTRY,
    PILOT_TEMPLATES,
    MessageTemplate,
    RenderedMessage,
    TemplateRegistrationError,
    TemplateRegistry,
    TemplateRenderError,
    TemplateScalar,
    build_pilot_registry,
)

__all__ = [
    "LEGACY_BR_S9_TEMPLATE_ID",
    "LEGACY_G1_01_TEMPLATE_ID",
    "LEGACY_G1_07_TEMPLATE_ID",
    "MESSAGE_TYPES",
    "PILOT_REGISTRY",
    "PILOT_TEMPLATES",
    "MessageTemplate",
    "RenderedMessage",
    "TemplateRegistrationError",
    "TemplateRegistry",
    "TemplateRenderError",
    "TemplateScalar",
    "build_pilot_registry",
]
