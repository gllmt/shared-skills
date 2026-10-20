# AGENTS Maintainer

Rendre les `AGENTS.md` et `CLAUDE.md` d'un dépôt exacts, courts et utiles, en
les confrontant au fonctionnement réel du projet. Le skill fonctionne avec
n'importe quelle stack (PHP, JavaScript, Python, etc.) et ne demande aucune
dépendance : il lit les fichiers du projet et, pour une mise à jour, modifie
uniquement les fichiers d'instructions demandés.

Conçu pour Codex (GPT-6 Astra) et Claude Code (Claude Opus 5.5), avec un seul
`SKILL.md` pour les deux.

## Ce qu'il fait

- **Audit** (par défaut) : lecture seule. Il signale les erreurs, les points
  non vérifiés et les questions à trancher, avec un diff proposé si utile.
- **Mise à jour** : il corrige et simplifie les fichiers demandés, sans toucher
  au reste du dépôt.

Il retire les répétitions, les conseils génériques et les rituels inutiles. Il
garde les règles métier, les validations obligatoires et les limites
d'autorisation. Il utilise les outils déclarés par le projet (pnpm, Bun, npm,
Yarn, Composer, Make, etc.) sans imposer les siens. Il ne lance pas les
commandes du projet. Git est facultatif.

## Utilisation

Dans Codex, l'invocation est explicite :

```text
$agents-maintainer Audite les fichiers d'instructions de ce dépôt.
```

```text
$agents-maintainer Simplifie ./AGENTS.md en gardant les règles métier.
```

Dans Claude Code :

```text
/agents-maintainer Audite les fichiers d'instructions de ce dépôt.
```

```text
/agents-maintainer Simplifie ./AGENTS.md et ./CLAUDE.md en gardant les règles métier.
```

Claude Code peut aussi choisir le skill seul quand la demande correspond à sa
description. Un nom de fichier sans chemin désigne le fichier du dossier visé,
jamais tous les fichiers du même nom.

## Limites

L'audit est statique : il ne prouve pas qu'une commande fonctionne. Un fichier
plus court n'est pas en soi une preuve de meilleurs résultats.

La lecture seule concerne les actions de l'agent. Codex et Claude Code peuvent
exécuter Git au démarrage, avant le skill, et déclencher des filtres configurés.
Une simple copie du dépôt ne garantit pas l'absence d'effets. Si cette garantie
est requise, une isolation de l'exécution et des permissions doit être établie
avant de lancer le client.

## Licence

[MIT](LICENSE).
