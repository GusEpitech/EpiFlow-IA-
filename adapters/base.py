"""Base commune des adaptateurs : un adaptateur par fournisseur, seul endroit
ou vivent les specificites (chemins, table palier -> modele, champs natifs)."""

import json
from dataclasses import dataclass

GENERATED_MARK = "epiflow:generated"


@dataclass
class Output:
    path: str  # relatif a la racine du projet
    content: str
    managed_section: bool = False  # True pour le contenu du fichier de contexte global


class Adapter:
    name = ""
    context_file = ""
    tier_models = {}  # palier -> modele (None : pas de modele force)
    supports_subagents = True
    native_fields = set()

    def __init__(self):
        self.warnings = []

    def warn(self, msg):
        self.warnings.append(msg)

    def convert(self, item, rendered_body):
        """Convertit un element deja rendu en fichiers. Ne rend pas le template."""
        raise NotImplementedError

    def context_section(self, items, settings):
        lines = ["Skills et agents EpiFlow installés :", ""]
        for it in sorted(items, key=lambda i: (i.kind, i.name)):
            lines.append("- `epiflow-%s` (%s) : %s" % (it.name, it.kind, it.description))
        return "\n".join(lines) + "\n"

    def drain_warnings(self):
        """Retourne les avertissements accumules et les vide (instances partagees)."""
        out, self.warnings = self.warnings, []
        return out

    def effective_tiers(self):
        """Paliers conserves apres fusion de ceux au modele identique (ou sans modele).
        Priorite : puissant > équilibré > rapide ; le palier le plus prioritaire
        represente le groupe. Retourne dans l'ordre de priorite."""
        kept, seen = [], set()
        for tier in ("puissant", "équilibré", "rapide"):
            model = self.tier_models.get(tier)
            if model in seen:
                continue
            seen.add(model)
            kept.append(tier)
        return kept

    def model_for(self, item):
        if item.tier is None:
            return None
        return self.tier_models.get(item.tier)


def yaml_scalar(value):
    """Valeur YAML sure (le JSON est du YAML valide)."""
    if isinstance(value, str) and value and value.replace("-", "").replace("_", "").isalnum():
        return value
    return json.dumps(value, ensure_ascii=False)


def frontmatter(fields):
    lines = ["---"]
    for key, value in fields.items():
        lines.append("%s: %s" % (key, yaml_scalar(value)))
    lines.append("---")
    return "\n".join(lines)


ADAPTERS = {}


def register(adapter_cls):
    ADAPTERS[adapter_cls.name] = adapter_cls()
    return adapter_cls
