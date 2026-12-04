#!/usr/bin/env python3
"""EpiFlow : onboarding et export du catalogue vers le projet d'un etudiant."""

import sys

if sys.version_info < (3, 7):
    sys.exit("EpiFlow demande Python 3.7 ou plus récent (version détectée : %d.%d). "
             "Installez une version plus récente de Python." % sys.version_info[:2])

import argparse  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

from adapters import ADAPTERS  # noqa: E402
from core import config, export  # noqa: E402
from core.catalog import LEVELS, CatalogError, load_catalog  # noqa: E402
from core.managed import ManagedSectionError  # noqa: E402
from core.templating import SettingsError  # noqa: E402
from core.yamlmini import YamlError  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent
CONFIG_NAME = "epiflow.yml"


def check_gh():
    if shutil.which("gh") is None:
        return "absent"
    try:
        r = subprocess.run(["gh", "auth", "status"], capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return "non connecté"
    return "ok" if r.returncode == 0 else "non connecté"


class _Usage(Exception):
    pass


class _FrenchFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, prefix or "utilisation : ")


class _ArgParser(argparse.ArgumentParser):
    def error(self, message):
        raise _Usage(message)


def _parser():
    p = _ArgParser(prog="epiflow.py", add_help=False, formatter_class=_FrenchFormatter,
                   description="EpiFlow : exporte vos skills et agents IA dans votre projet.")
    p._optionals.title = "options"
    p.add_argument("-h", "--help", action="help", help="affiche cette aide")
    p.add_argument("--project", default=".", help="dossier du projet (défaut : dossier courant)")
    p.add_argument("--niveau", help="niveau : " + " | ".join(LEVELS))
    p.add_argument("--provider", action="append", help="fournisseur (répétable)")
    p.add_argument("--tickets", help="source de tickets : jira | github | trello | aucune")
    p.add_argument("--guidage", help="guidage : " + " | ".join(config.GUIDAGES))
    p.add_argument("--autonomie", help="autonomie : " + " | ".join(config.AUTONOMIES))
    p.add_argument("--include", action="append", help="élément à ajouter (répétable)")
    p.add_argument("--exclude", action="append", help="élément à retirer (répétable)")
    p.add_argument("--non-interactive", action="store_true", help="ne pose aucune question")
    p.add_argument("--export-only", action="store_true", help="relit epiflow.yml et réexporte")
    p.add_argument("--dry-run", action="store_true", help="simule sans rien écrire")
    return p


def _ask(input_fn, out, question, valid, default=None):
    while True:
        suffix = " [%s]" % default if default else ""
        ans = input_fn("%s (%s)%s : " % (question, " | ".join(valid), suffix)).strip()
        if not ans and default:
            return default
        if config.canonical(ans, valid) in valid:
            return config.canonical(ans, valid)
        print("Réponse invalide. Valeurs possibles : %s" % ", ".join(valid), file=out)


def _ask_providers(input_fn, out):
    valid = sorted(ADAPTERS)
    while True:
        ans = input_fn("Fournisseur(s) IA (%s), séparés par des virgules : " % " | ".join(valid))
        chosen = [a.strip() for a in ans.split(",") if a.strip()]
        if chosen and all(c in valid for c in chosen):
            return chosen
        print("Réponse invalide. Valeurs possibles : %s" % ", ".join(valid), file=out)


def _build_config(args, catalog, input_fn, out):
    interactive = not args.non_interactive
    level = args.niveau
    if level is None:
        if not interactive:
            raise config.ConfigError("niveau manquant : utilisez --niveau (%s)" % ", ".join(LEVELS))
        level = _ask(input_fn, out, "Votre niveau", LEVELS)
    cfg = config.default_for(level, catalog)
    if args.guidage:
        cfg["guidage"] = config.canonical(args.guidage, config.GUIDAGES)
    if args.autonomie:
        cfg["autonomie"] = config.canonical(args.autonomie, config.AUTONOMIES)
    if args.provider:
        cfg["providers"] = list(args.provider)
    elif interactive:
        cfg["providers"] = _ask_providers(input_fn, out)
    else:
        raise config.ConfigError("aucun fournisseur : utilisez --provider (valeurs : %s)" % ", ".join(sorted(ADAPTERS)))
    if args.tickets:
        cfg["ticket_source"] = config.canonical(args.tickets, config.TICKET_SOURCES)
    elif interactive:
        cfg["ticket_source"] = _ask(input_fn, out, "Source de tickets", config.TICKET_SOURCES, "aucune")
    cfg["include"] = list(args.include or [])
    cfg["exclude"] = list(args.exclude or [])
    return cfg


def _ticket_help(cfg, out):
    src = cfg["ticket_source"]
    if src == "github":
        state = check_gh()
        if state == "absent":
            print("Attention : l'outil 'gh' (GitHub CLI) est introuvable. Installez-le puis lancez 'gh auth login'.", file=out)
        elif state == "non connecté":
            print("Attention : 'gh' n'est pas connecté. Lancez 'gh auth login'.", file=out)
        else:
            print("GitHub : 'gh' est installé et connecté.", file=out)
    elif src in ("jira", "trello"):
        print("%s : activez le serveur MCP officiel de %s dans votre outil IA (suivez la documentation "
              "de l'éditeur). EpiFlow n'écrit aucune configuration MCP ni identifiant." % (src.capitalize(), src.capitalize()), file=out)
    else:
        print("Sans source de tickets : collez le texte du ticket dans la conversation.", file=out)


def _report(rep, out, dry_run):
    print("Export simulé (rien n'a été écrit)." if dry_run else "Export terminé.", file=out)
    print("Fichiers écrits : %d" % len(rep.written), file=out)
    print("Fichiers inchangés : %d" % len(rep.unchanged), file=out)
    print("Fichiers supprimés : %d" % len(rep.pruned), file=out)
    for w in rep.warnings:
        print("Avertissement : %s" % w, file=out)


def main(argv=None, input_fn=input, out=sys.stdout, catalog_root=None):
    try:
        args = _parser().parse_args(argv)
    except _Usage as e:
        print("Erreur d'usage : %s" % e, file=out)
        return 2
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    root = Path(catalog_root) if catalog_root else REPO_ROOT / "catalog"
    project = Path(args.project)
    try:
        if not project.is_dir():
            raise config.ConfigError("le dossier projet '%s' n'existe pas" % project)
        if project.resolve() == REPO_ROOT:
            raise config.ConfigError("'%s' est le clone d'EpiFlow lui-même : indiquez le dossier de votre "
                                     "projet avec --project" % project)
        catalog = load_catalog(root)
        cfg_path = project / CONFIG_NAME
        if args.export_only:
            if not cfg_path.is_file():
                raise config.ConfigError("%s est introuvable : lancez d'abord l'onboarding" % cfg_path)
            cfg = config.load(cfg_path)
        else:
            try:
                cfg = _build_config(args, catalog, input_fn, out)
            except (EOFError, KeyboardInterrupt):
                print("Onboarding interrompu : aucun fichier n'a été écrit.", file=out)
                return 2
        config.validate(cfg, catalog)
        rep = export.run(project, cfg, root, dry_run=args.dry_run)
        if not args.export_only and not args.dry_run:
            try:
                config.write(cfg_path, cfg)
            except OSError as e:
                raise config.ConfigError("%s : écriture impossible (%s)" % (cfg_path, e))
    except (config.ConfigError, export.ExportError, ManagedSectionError, CatalogError, SettingsError, YamlError) as e:
        print("Erreur : %s" % e, file=out)
        return 2
    _ticket_help(cfg, out)
    _report(rep, out, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
