# Skill `rapport-diff` — Design court

Date : 2026-12-04 · Statut : à valider

## Intention
Un débutant qui vient de voir son code changer (par l'IA ou par lui) ouvre un rapport **ludique et visuel** qui lui explique ce qui a bougé, pour qu'il **comprenne son propre code** au lieu de seulement le recevoir. Idée de l'utilisateur ; format choisi par lui : un résumé textuel dans l'outil IA **et** une page HTML qui s'ouvre dans le navigateur.

## Objectifs / non-objectifs / anti-objectif
- Objectif : analyser un diff git et produire (1) un rapport textuel dans la conversation, toujours ; (2) une page HTML autonome avec graphiques et schémas.
- Non-objectifs : pas de script ni de fichier annexe livré avec le skill (l'export ne copie que `SKILL.md`), pas de bibliothèque JS ou de CDN, pas d'analyse sémantique profonde du code (c'est le rôle de `pedagogue`), pas de revue de code.
- **Anti-objectif :** un rapport qui permet de tout comprendre sans regarder son code. Le rapport doit donc renvoyer l'étudiant vers son code (fichiers et lignes à ouvrir) et lui poser une ou deux questions de compréhension.

## Approches considérées
| | Approche | Verdict |
|---|---|---|
| **A** | L'IA écrit la page HTML elle-même à partir d'un modèle fixe embarqué dans le skill ; les chiffres viennent de commandes git (`git diff --numstat`, `--stat`), pas d'une estimation | **Choisie par l'utilisateur** |
| B | Script Python livré avec le skill, qui génère toujours la même page | Plus fiable, mais l'export doit apprendre à copier des fichiers annexes (garanties de sécurité, tests) : reportable plus tard sans rien perdre |

## Conception (A)
- **Élément :** `catalog/skills/rapport-diff/SKILL.md`, niveau `débutant`, ajouté à `levels.yml` aux trois niveaux (listes cumulatives). Prompt interne en anglais, réponses à l'étudiant en français, comme les autres skills ; réglages `{{guidage}}` / `{{autonomie}}` intégrés comme ailleurs.
- **Source du diff :** par défaut les changements non commités (`git diff` + fichiers non suivis) ; s'il n'y en a pas, le dernier commit ; l'étudiant peut demander une plage (`main..HEAD`, un commit). En cas d'ambiguïté, une question courte. Lecture seule : le skill ne modifie jamais le code.
- **Rapport textuel (toujours) :** en quelques lignes : l'essentiel en une phrase, les fichiers touchés avec leur rôle, 3 à 5 changements expliqués avec le *pourquoi*, un point d'attention, puis une ou deux questions à l'étudiant et la liste « à ouvrir dans votre code ».
- **Page HTML :** un seul fichier, CSS et SVG en ligne, aucun réseau, lisible hors connexion et en thème clair ou sombre. Sections : résumé, **barres SVG par fichier** (ajouts/suppressions d'après `--numstat`), **schéma des fichiers touchés** regroupés par dossier avec leurs liens, **« avant → après »** pour les changements importants (extraits courts, échappés), glossaire des termes nouveaux, questions à se poser. Ton ludique mais sobre, texte en français. Contenu inséré toujours échappé (pas de HTML brut issu du code).
- **Chiffres :** uniquement ceux de git ; l'IA n'invente aucun chiffre et indique « non mesuré » si une commande échoue. Gros diff : le rapport se limite aux fichiers les plus touchés et le dit.
- **Sortie :** `docs/rapports/rapport-AAAA-MM-JJ-HHMM.html`, jamais d'écrasement. Écrire le fichier et ouvrir le navigateur suivent le réglage d'autonomie : sous `suggère`, l'IA donne le chemin et la commande d'ouverture sans rien lancer.
- **Fidélité entre providers :** le même texte pour Claude, Antigravity et Codex (le skill n'utilise que les outils de base : shell et écriture de fichier).

## Tests
Ajoutés à `tests/` (stdlib) : le skill existe et figure dans `levels.yml` au niveau débutant ; le frontmatter est valide ; l'export contient `epiflow-rapport-diff` pour les trois providers ; le texte rendu contient les garde-fous (lecture seule, échappement, pas de CDN, question de compréhension) pour chaque combinaison de réglages ; `docs/` et le tableau du README sont mis à jour (le test existant exige que le tableau liste exactement le catalogue).

## Mes choix (à corriger)
- Nom `rapport-diff`, niveau débutant, dossier `docs/rapports/`, ordre des sections de la page, thème clair/sombre automatique.
- Le dossier `docs/rapports/` n'est pas ignoré par git (c'est un livrable que l'étudiant peut garder ou supprimer).
- Pas de graphique de « complexité » ni de score : seulement ce que git mesure.

## Laissé au constructeur
Le gabarit HTML exact (classes CSS, palette), la formulation des questions de compréhension, et le seuil à partir duquel un diff est jugé « gros ».
