"""Export du catalogue vers un projet etudiant : catalogue -> templating -> adaptateurs -> fichiers.

Regles de surete (le projet appartient a l'etudiant) :
- un fichier n'est ecrit que s'il est absent ou porte l'en-tete EpiFlow ; un fichier
  utilisateur a un chemin epiflow-* est laisse intact (avertissement) ;
- les fichiers de contexte (CLAUDE.md, ...) ne sont modifies qu'entre les marqueurs ;
- aucun lien symbolique n'est suivi ni remplace ; rien n'est ecrit hors du projet ;
- tout est calcule avant d'ecrire : une section abimee annule l'export entier ;
- ecritures atomiques, et aucune ecriture quand le contenu est identique.

Reste neutre vis-a-vis des fournisseurs : chemins et formats viennent des adaptateurs.
"""

import os
import stat
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath

from adapters import ADAPTERS
from adapters.base import Output
from core.catalog import TIER_SLUGS, TIERS, CatalogError, load_catalog, select_items
from core.managed import ManagedSectionError, is_generated, upsert_section
from core.templating import (IMPLEMENTER, TIER_HINTS, BlockError, SettingsError, UnknownVariableError,
                             render)

REPO_ROOT = Path(__file__).resolve().parent.parent
PREFIX = "epiflow-"
SETTINGS_KEYS = ("niveau", "guidage", "autonomie", "ticket_source")
LIST_KEYS = ("providers", "include", "exclude")
_TMP_PREFIX = ".epiflow-tmp-"


class ExportError(Exception):
    """Export refuse ou impossible (message en francais)."""


@dataclass
class ExportReport:
    written: list = field(default_factory=list)
    unchanged: list = field(default_factory=list)
    pruned: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


@dataclass
class _Write:
    rel: str
    target: Path
    data: bytes
    old: "bytes | None"
    mode: int


def run(project, config, catalog_root, dry_run=False):
    project = _check_project(project)
    adapters = _check_config(config)
    try:
        catalog = load_catalog(catalog_root)
        items = select_items(catalog, config["niveau"], config["include"], config["exclude"])
        report = ExportReport()
        outputs = _collect_outputs(adapters, items, catalog, config, report)
    except (CatalogError, SettingsError, BlockError, UnknownVariableError) as e:
        raise ExportError(str(e)) from e

    writes = _plan_writes(project, outputs, report)
    expected = {rel for (_, rel, _) in outputs}
    report.pruned = _plan_prune(project, list(ADAPTERS.values()), expected, report)

    if not dry_run:
        for w in writes:
            _apply_write(project, w, report)
        for rel in list(report.pruned):
            _apply_prune(project, rel, report)
    return report


def _check_project(project):
    p = Path(project)
    if not p.exists():
        raise ExportError("le dossier projet '%s' n'existe pas" % p)
    if not p.is_dir():
        raise ExportError("'%s' n'est pas un dossier" % p)
    resolved = p.resolve()
    if resolved == REPO_ROOT:
        raise ExportError("'%s' est le clone d'EpiFlow lui-même : indiquez le dossier de votre projet" % p)
    return resolved


def _check_config(config):
    for key in SETTINGS_KEYS + LIST_KEYS:
        if key not in config:
            raise ExportError("réglage manquant dans la configuration : '%s'" % key)
    for key in LIST_KEYS:
        value = config[key]
        if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) for v in value):
            raise ExportError("'%s' doit être une liste de noms" % key)
    valid = ", ".join(sorted(ADAPTERS))
    if not config["providers"]:
        raise ExportError("aucun fournisseur configuré (valeurs : %s)" % valid)
    adapters = []
    for name in config["providers"]:
        if name not in ADAPTERS:
            raise ExportError("fournisseur inconnu '%s' (valeurs : %s)" % (name, valid))
        if ADAPTERS[name] not in adapters:
            adapters.append(ADAPTERS[name])
    return adapters


def expand_items(adapter, items):
    """Elements effectivement exportes pour un adaptateur (copies, le catalogue n'est pas
    modifie). Sans sous-agents (repli sequentiel), aucun agent n'est produit. Un agent
    expand_tiers devient un agent <nom>-<palier sans accent> par palier, du
    moins au plus puissant, chacun avec son palier (donc son modele)."""
    out = []
    for it in items:
        if it.kind == "agent" and not adapter.supports_subagents:
            continue
        if not it.expand_tiers:
            out.append(it)
            continue
        for tier in TIERS:
            out.append(replace(
                it, name="%s-%s" % (it.name, TIER_SLUGS[tier]), tier=tier, expand_tiers=False,
                description="%s Tier %s: %s." % (it.description, tier, TIER_HINTS[tier])))
    return out


def _collect_outputs(adapters, items, catalog, config, report):
    """Rend et convertit tous les elements. Retourne [(adaptateur, chemin relatif, Output)]."""
    settings = {k: config[k] for k in SETTINGS_KEYS}
    outputs, seen = [], {}  # seen : chemin -> (adaptateur, Output)
    for adapter in adapters:
        adapter.drain_warnings()  # instances partagees : on repart d'une liste vide
        try:
            produced = []
            exported = expand_items(adapter, items)
            # paliers des implementeurs reellement produits, pour {{implementer_agents}}
            implementer_tiers = []
            if adapter.supports_subagents and any(it.kind == "agent" and it.name == IMPLEMENTER
                                                  and it.expand_tiers for it in items):
                implementer_tiers = list(TIERS)
            # agents du catalogue (noms avant declinaison) reellement produits ; vide en sequentiel
            installed_agents = set()
            if adapter.supports_subagents:
                installed_agents = {it.name for it in items if it.kind == "agent"}
            for it in exported:
                body = render(it, adapter.name, settings, catalog.settings,
                              supports_subagents=adapter.supports_subagents,
                              implementer_tiers=implementer_tiers, installed_agents=installed_agents)
                produced.extend(adapter.convert(it, body))
            produced.append(Output(adapter.context_file, adapter.context_section(exported, settings, catalog.settings), True))
        finally:
            report.warnings.extend(adapter.drain_warnings())
        own = set()
        for out in produced:
            rel = _check_output_path(adapter, out)
            if rel in own:
                raise ExportError("chemin produit deux fois : %s" % rel)
            own.add(rel)
            if rel in seen:
                # chemin partage entre fournisseurs (.agents/skills, AGENTS.md) : tolere si
                # le contenu est identique (ecrit une seule fois), sinon export annule
                other, prev = seen[rel]
                if prev.content != out.content or prev.managed_section != out.managed_section:
                    raise ExportError(
                        "export annulé, aucun fichier modifié : les fournisseurs '%s' et '%s' génèrent "
                        "un contenu différent pour %s (chemin partagé). C'est un bug d'EpiFlow, "
                        "pas votre choix : signalez-le, et en attendant ne gardez qu'un seul des "
                        "deux fournisseurs." % (other.name, adapter.name, rel))
                continue
            seen[rel] = (adapter, out)
            outputs.append((adapter, rel, out))
    return outputs


def _check_output_path(adapter, out):
    """Chemin relatif sur, et (hors section geree) sous une racine de l'adaptateur
    avec le prefixe epiflow-. Une violation est une erreur de programmation."""
    p = PurePosixPath(out.path)
    if (not out.path or "\\" in out.path or p.is_absolute()
            or any(part in ("", ".", "..") for part in p.parts)):
        raise ExportError("chemin de sortie invalide (%s) : %s" % (adapter.name, out.path))
    if not out.managed_section:
        ok = False
        for root in adapter.output_roots:
            rp = PurePosixPath(root).parts
            if len(p.parts) > len(rp) and p.parts[:len(rp)] == rp and p.parts[len(rp)].startswith(PREFIX):
                ok = True
        if not ok:
            raise ExportError("chemin de sortie hors des dossiers EpiFlow (%s) : %s" % (adapter.name, out.path))
    return p.as_posix()


def _unsafe_ancestor(project, rel):
    """Message si un dossier parent existant est un lien symbolique ou n'est pas un
    dossier (on ne suit jamais un lien : il pourrait mener hors du projet)."""
    current = project
    for part in PurePosixPath(rel).parts[:-1]:
        current = current / part
        try:
            st = os.lstat(current)
        except FileNotFoundError:
            return None  # le reste sera cree
        if stat.S_ISLNK(st.st_mode):
            return "'%s' est un lien symbolique (non suivi par EpiFlow)" % current.relative_to(project).as_posix()
        if not stat.S_ISDIR(st.st_mode):
            return "'%s' n'est pas un dossier" % current.relative_to(project).as_posix()
    return None


def _default_mode():
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def _plan_writes(project, outputs, report):
    writes, errors = [], []
    for _, rel, out in outputs:
        target = project / rel
        problem = _unsafe_ancestor(project, rel)
        if problem:
            report.warnings.append("%s : ignoré, %s" % (rel, problem))
            continue
        try:
            st = os.lstat(target)
        except FileNotFoundError:
            st = None
        if st is not None and stat.S_ISLNK(st.st_mode):
            report.warnings.append("%s : lien symbolique, laissé intact" % rel)
            continue
        if st is not None and not stat.S_ISREG(st.st_mode):
            report.warnings.append("%s : existe mais n'est pas un fichier, laissé intact" % rel)
            continue
        try:
            old = target.read_bytes() if st is not None else None
        except OSError as e:
            report.warnings.append("%s : illisible (%s), laissé intact" % (rel, e))
            continue
        text = _decode(old)
        if out.managed_section:
            if old is not None and text is None:
                report.warnings.append("%s : fichier non UTF-8, section EpiFlow non mise à jour" % rel)
                continue
            try:
                new = upsert_section(text, out.content)
            except ManagedSectionError as e:
                errors.append("%s : %s" % (rel, e))
                continue
        else:
            if old is not None and (text is None or not is_generated(text)):
                report.warnings.append(
                    "%s : fichier existant non généré par EpiFlow, laissé intact "
                    "(renommez-le ou supprimez-le pour installer la version EpiFlow)" % rel)
                continue
            new = out.content
        data = new.encode("utf-8")
        if data == old:
            report.unchanged.append(rel)
            continue
        mode = stat.S_IMODE(st.st_mode) if st is not None else _default_mode()
        writes.append(_Write(rel, target, data, old, mode))
        report.written.append(rel)
    if errors:
        raise ExportError("export annulé, aucun fichier modifié :\n" + "\n".join(errors))
    return writes


def _decode(data):
    if data is None:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _generated_file(path):
    """Vrai si path est un fichier ordinaire (pas un lien) portant l'en-tete EpiFlow."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        text = _decode(Path(path).read_bytes())
    except OSError:
        return False
    return text is not None and is_generated(text)


def _plan_prune(project, adapters, expected, report):
    """Fichiers generes epiflow-* des racines de tous les adaptateurs qui ne sont
    plus produits. Les liens symboliques ne sont ni suivis ni supprimes."""
    pruned = []
    for adapter in adapters:
        for root in adapter.output_roots:
            if _unsafe_ancestor(project, root + "/x"):
                continue
            rootdir = project / root
            if not rootdir.is_dir() or rootdir.is_symlink():
                continue
            candidates = []
            try:
                with os.scandir(rootdir) as it:
                    entries = sorted(it, key=lambda e: e.name)
            except OSError as e:
                raise ExportError("%s : dossier illisible (%s)" % (root, e)) from e
            for entry in entries:
                if not entry.name.startswith(PREFIX) or entry.is_symlink():
                    continue
                if entry.is_file(follow_symlinks=False):
                    candidates.append(Path(entry.path))
                elif entry.is_dir(follow_symlinks=False):
                    for dirpath, dirnames, filenames in os.walk(entry.path):  # ne suit pas les liens
                        dirnames.sort()
                        for name in sorted(filenames):
                            candidates.append(Path(dirpath) / name)
            for path in candidates:
                rel = path.relative_to(project).as_posix()
                if rel not in expected and _generated_file(path):
                    pruned.append(rel)
    return sorted(set(pruned))  # les racines peuvent etre partagees entre adaptateurs


def _apply_write(project, w, report):
    # le fichier (et ses dossiers parents) ne doivent pas avoir change depuis la planification
    if _unsafe_ancestor(project, w.rel):
        report.written.remove(w.rel)
        report.warnings.append("%s : dossier parent modifié pendant l'export, laissé intact" % w.rel)
        return
    try:
        st = os.lstat(w.target)
        current = None if stat.S_ISLNK(st.st_mode) else w.target.read_bytes()
        changed = stat.S_ISLNK(st.st_mode) or current != w.old
    except FileNotFoundError:
        changed = w.old is not None
    if changed:
        report.written.remove(w.rel)
        report.warnings.append("%s : modifié pendant l'export, laissé intact" % w.rel)
        return
    tmp = None
    try:
        w.target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=_TMP_PREFIX, dir=w.target.parent)
        with os.fdopen(fd, "wb") as f:
            f.write(w.data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, w.mode)
        os.replace(tmp, w.target)
        tmp = None
    except OSError as e:
        raise ExportError("%s : écriture impossible (%s)" % (w.rel, e)) from e
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _apply_prune(project, rel, report):
    path = project / rel
    if _unsafe_ancestor(project, rel) or not _generated_file(path):
        report.pruned.remove(rel)
        return
    try:
        os.remove(path)
    except OSError as e:
        report.pruned.remove(rel)
        report.warnings.append("%s : suppression impossible (%s)" % (rel, e))
        return
    # retire les dossiers epiflow-* devenus vides, sans remonter jusqu'a la racine
    parts = PurePosixPath(rel).parts
    for depth in range(len(parts) - 1, 0, -1):
        d = project.joinpath(*parts[:depth])
        if not any(parts[i].startswith(PREFIX) for i in range(depth)):
            break
        try:
            d.rmdir()  # echoue si non vide : c'est voulu
        except OSError:
            break
