# Skills y Agentes

En v3.1.0 las skills siguen siendo el entrypoint canónico de `/pspo-agent:<nombre>`. El catalogo principal se reduce: `start` es el punto de entrada, `assign` y `dependencies` son fases de `sprint-plan`, y `validate` concentra la revision. `sync` y `release-notes` son skills nuevas.

## Skills

Fuente:

- [`../skills/`](../skills/)

| Skill | Archivo | Herramientas | Rol en el flujo |
|---|---|---|---|
| `start` | [`../skills/start/SKILL.md`](../skills/start/SKILL.md) | `Read, Grep, Glob, Write, Edit, Bash, Agent, AskUserQuestion` | router de entrada, proveedor y estado de publicación |
| `pspo` | [`../skills/pspo/SKILL.md`](../skills/pspo/SKILL.md) | igual que `start` | alias de entrada |
| `help` | [`../skills/help/SKILL.md`](../skills/help/SKILL.md) | `Read` | catálogo de skills |
| `autopilot` | [`../skills/autopilot/SKILL.md`](../skills/autopilot/SKILL.md) | `Read, Glob, Write, AskUserQuestion` | orquestación autónoma; soporta `--headless` / `PSPO_HEADLESS=1` |
| `product-phase` | [`../skills/product-phase/SKILL.md`](../skills/product-phase/SKILL.md) | sin delegación a agentes; `user-invocable: false` | fase no interactiva de producto |
| `onboarding` | [`../skills/onboarding/SKILL.md`](../skills/onboarding/SKILL.md) | incluye `Bash` controlado | router de proveedor, credenciales y destino remoto |
| `discovery` | [`../skills/discovery/SKILL.md`](../skills/discovery/SKILL.md) | `Agent, AskUserQuestion` | descubrimiento guiado |
| `analyze` | [`../skills/analyze/SKILL.md`](../skills/analyze/SKILL.md) | `Agent, AskUserQuestion` | análisis desde documento |
| `generate-stories` | [`../skills/generate-stories/SKILL.md`](../skills/generate-stories/SKILL.md) | `Agent, AskUserQuestion` | historias desde contexto |
| `audit` | [`../skills/audit/SKILL.md`](../skills/audit/SKILL.md) | `Agent, AskUserQuestion` | auditoría de fondo |
| `validate` | [`../skills/validate/SKILL.md`](../skills/validate/SKILL.md) | `Agent, AskUserQuestion` | aprobación de HUs |
| `save-docs` | [`../skills/save-docs/SKILL.md`](../skills/save-docs/SKILL.md) | `Read, Grep, Glob, Write, Edit` | persistencia local |
| `team` | [`../skills/team/SKILL.md`](../skills/team/SKILL.md) | `Agent, AskUserQuestion` | equipo y CSV compatible |
| `assign` | [`../skills/assign/SKILL.md`](../skills/assign/SKILL.md) | `Agent, AskUserQuestion` | reparto de ownership |
| `dependencies` | [`../skills/dependencies/SKILL.md`](../skills/dependencies/SKILL.md) | `Agent, AskUserQuestion` | dependencias y bloqueos |
| `sprint-plan` | [`../skills/sprint-plan/SKILL.md`](../skills/sprint-plan/SKILL.md) | `Agent, AskUserQuestion` | DoD, capacidad y sprint |
| `publish` | [`../skills/publish/SKILL.md`](../skills/publish/SKILL.md) | `Bash, Agent, AskUserQuestion` | publicación en Trello, Notion o GitHub Projects |
| `sprint-review` | [`../skills/sprint-review/SKILL.md`](../skills/sprint-review/SKILL.md) | `Agent, AskUserQuestion` | revisión de sprint en el proveedor activo |
| `sync` | [`../skills/sync/SKILL.md`](../skills/sync/SKILL.md) | `Agent, AskUserQuestion` | grooming y re-sincronización idempotente |
| `release-notes` | [`../skills/release-notes/SKILL.md`](../skills/release-notes/SKILL.md) | `Agent, AskUserQuestion` | resumen de release para stakeholders |
| `export` | [`../skills/export/SKILL.md`](../skills/export/SKILL.md) | `Read, Grep, Glob, Write, AskUserQuestion` | exportación |
| `update` | [`../skills/update/SKILL.md`](../skills/update/SKILL.md) | `Read, Bash` | delega en `claude plugin update`; no es de catálogo principal |

Las skills `onboarding` y `publish` delegan el detalle de proveedor en `trello.md`, `notion.md` y `github.md`.

## Agentes

Fuente:

- [`../agents/`](../agents/)

| Agente | Archivo | maxTurns | Función |
|---|---|---|---|
| `product-owner` | [`../agents/product-owner.md`](../agents/product-owner.md) | 40 | discovery y generación de historias |
| `requirement-analyst` | [`../agents/requirement-analyst.md`](../agents/requirement-analyst.md) | 40 | análisis de requisitos |
| `publisher` | [`../agents/publisher.md`](../agents/publisher.md) | 50 | publicación en Trello, Notion y GitHub Projects |
| `sprint-planner` | [`../agents/sprint-planner.md`](../agents/sprint-planner.md) | 30 | capacidad y sprint |
| `culture-guardian` | [`../agents/culture-guardian.md`](../agents/culture-guardian.md) | 20 | estilo; modelo `haiku` y `memory: project` |
| `senior-auditor` | [`../agents/senior-auditor.md`](../agents/senior-auditor.md) | 30 | auditoría de solo lectura |

Los subagentes de plugin no declaran `permissionMode`, `mcpServers` ni `hooks`.

## Relaciones importantes

### Skills que delegan

- `analyze` -> `requirement-analyst`
- `discovery` -> `product-owner`
- `generate-stories` -> `product-owner`
- `audit` -> `senior-auditor`
- `team` -> `sprint-planner`
- `sprint-plan` -> `sprint-planner`
- `publish` -> `publisher` o fallback oficial

### Skills que no deben delegar

- `autopilot`
- `product-phase`
- `save-docs`

## Reglas de negocio destacadas

- el CSV de equipo no depende de llamarse `team.csv`
- `publish` exige resumen + `.md` + asignación real
- `HU-00` o visión es un artefacto de primer nivel
- `Sprint actual` es legacy; el estado correcto es `Sprint activo`
- la selección del proveedor remoto se persiste en `.pspo-agent/runtime/publish-provider.json`
