# Shared Skills

Des skills réutilisables pour les agents de code. Chaque dossier sous `skills/`
contient un skill autonome, ses instructions et ses ressources.

## Skills disponibles

| Skill | Usage | Outils visés |
| --- | --- | --- |
| [agents-maintainer](skills/agents-maintainer/README.md) | Auditer et simplifier les AGENTS.md et CLAUDE.md à partir du projet réel. | Codex, Claude Code |

Les prérequis, exemples et limites sont décrits dans le README de chaque skill.

## Installation

Depuis une copie de ce dépôt, prenez le dossier complet `skills/<skill>/`,
puis copiez-le dans un seul emplacement par outil :

| Outil | Pour votre compte | Pour un projet |
| --- | --- | --- |
| Codex | `~/.agents/skills/<skill>/` | `.agents/skills/<skill>/` |
| Claude Code | `~/.claude/skills/<skill>/` | `.claude/skills/<skill>/` |

Par exemple, pour `agents-maintainer`, copiez `skills/agents-maintainer/` vers
`~/.agents/skills/agents-maintainer/` pour Codex ou
`~/.claude/skills/agents-maintainer/` pour Claude Code.
Gardez toutes les ressources du dossier. Si la destination existe, comparez les
versions avant de la mettre à jour.

Sources vérifiées le 20 octobre 2026 : [skills Codex](https://learn.chatgpt.com/docs/build-skills)
et [skills Claude Code](https://code.claude.com/docs/en/skills).

## Licence

[MIT](LICENSE). Chaque skill inclut aussi sa licence pour pouvoir être copié seul.
