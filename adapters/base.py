"""Base commune des adaptateurs : un adaptateur par fournisseur, seul endroit
ou vivent les specificites (chemins, table palier -> modele, champs natifs)."""

import json
from dataclasses import dataclass

from core.templating import _need, _text, provider_overrides

GENERATED_MARK = "epiflow:generated"


@dataclass
class Output:
    path: str  # relatif a la racine du projet
    content: str
    managed_section: bool = False  # True pour le contenu du fichier de contexte global


class Adapter:
    name = ""
    context_file = ""
    # dossiers (relatifs au projet) ou vivent les fichiers generes ; seuls ces
    # dossiers sont examines pour elaguer les fichiers epiflow-* deselectionnes
    output_roots = ()
    tier_models = {}  # palier -> modele (None : pas de modele force)
    supports_subagents = True
    display_name = ""  # nom lisible, utilise dans les avertissements
    native_fields = set()  # champs acceptes pour les agents (et les skills si skill_fields est None)
    skill_fields = None  # champs acceptes pour les skills ; None : memes que native_fields
    managed_fields = frozenset({"name", "description"})

    def __init__(self):
        self.warnings = []

    def warn(self, msg):
        self.warnings.append(msg)

    def convert(self, item, rendered_body):
        """Convertit un element deja rendu en fichiers. Ne rend pas le template."""
        raise NotImplementedError

    def context_section(self, items, settings, catalog_settings):
        """Section geree du fichier de contexte global : le seul fichier toujours lu par
        l'IA, donc il porte les regles d'apprentissage (identiques pour les 3 fournisseurs)."""
        niveau = _need(settings, "niveau")
        guidage = _need(settings, "guidage")
        autonomie = _need(settings, "autonomie")
        lines = [
            "## EpiFlow learning rules",
            "",
            "This project is used by a student who is learning. The rules below apply to EVERY request "
            "in this project, even when no EpiFlow skill is invoked. Reply to the student in French.",
            "",
            "- Student level: %s." % niveau,
            "- Guidance (`%s`): %s" % (guidage, _text(catalog_settings, "guidage", guidage)),
            "- Autonomy (`%s`): %s" % (autonomie, _text(catalog_settings, "autonomie", autonomie)),
            "",
            "Skills et agents EpiFlow installés :",
            "",
        ]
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


def build_fields(adapter, item):
    """Champs de frontmatter d'un element : nom prefixe, description, modele du palier
    (agents), puis overrides du fournisseur filtres par champs natifs.
    Retourne (nom prefixe, champs)."""
    name = "epiflow-" + item.name
    fields = {"name": name, "description": item.description}
    is_agent = item.kind == "agent"
    if is_agent:
        model = adapter.model_for(item)
        if model:
            fields["model"] = model
    allowed = adapter.native_fields
    if not is_agent and adapter.skill_fields is not None:
        allowed = adapter.skill_fields
    for key, value in provider_overrides(item, adapter.name).items():
        if key in adapter.managed_fields:
            adapter.warn("%s : champ '%s' géré par EpiFlow, override ignoré" % (item.source, key))
        elif key in allowed:
            fields[key] = value
        else:
            adapter.warn("%s : champ '%s' non supporté par %s, ignoré"
                         % (item.source, key, adapter.display_name))
    return name, fields


def markdown_document(adapter, item, rendered_body):
    """Document markdown (frontmatter + marque + corps). Retourne (nom prefixe, contenu)."""
    name, fields = build_fields(adapter, item)
    content = "%s\n<!-- %s -->\n%s" % (frontmatter(fields), GENERATED_MARK, rendered_body)
    if not content.endswith("\n"):
        content += "\n"
    return name, content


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
