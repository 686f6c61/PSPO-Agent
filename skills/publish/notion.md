## Ruta Notion

Si el proveedor activo es `notion`, usa esta ruta y NO sigas por la parte de Trello:

### Prerequisitos de Notion

- `NOTION_TOKEN` valido
- `NOTION_PARENT_PAGE_ID` accesible
- si existe `NOTION_DATABASE_ID`, debe seguir siendo valido

Si falta algo, redirige a `/pspo-agent:onboarding`.

### Flujo Notion

1. Valida localmente:
   - `docs/historias/HU-*.md`
   - `docs/backlog.md`
   - `docs/vision.md`
2. Verifica acceso:
   - `.pspo-agent/runtime/notion-fallback.sh env-status --pretty`
   - `.pspo-agent/runtime/notion-fallback.sh verify-credentials --pretty`
   - `.pspo-agent/runtime/notion-fallback.sh retrieve-page {NOTION_PARENT_PAGE_ID} --pretty`
3. Si faltan `NOTION_PROJECT_PAGE_ID` o `NOTION_DATABASE_ID`:
   - crea estructura zero-template con `.pspo-agent/runtime/notion-fallback.sh create-project --pretty`
   - persiste IDs con `.pspo-agent/runtime/notion-fallback.sh save-project-targets --pretty`
4. Garantiza el schema de dependencias:
   - ejecuta `.pspo-agent/runtime/notion-fallback.sh ensure-dependency-relations --pretty`
   - la base debe exponer `Bloqueada_por` y `Bloquea` como relacion dual
5. Garantiza `HU-00`:
   - sincroniza `docs/vision.md` con `.pspo-agent/runtime/notion-fallback.sh sync-vision-from-markdown --pretty`
   - si no existe pagina de vision en el proyecto, debe crearla y persistir `NOTION_VISION_PAGE_ID`
6. Carril principal recomendado:
   - si ya tienes `docs/vision.md` y `docs/historias/HU-*.md`, usa `.pspo-agent/runtime/notion-fallback.sh sync-stories-from-folder --pretty`
   - ese carril debe ejecutar `HU-00`, create/update de HUs, adjuntos y dependencias en dos pasadas
   - el resultado debe reportar `unresolvedAssignments` y `attachmentSkips`
   - ese carril debe dejar tambien `docs/publish-report.md` con el resumen local del lote Notion
7. Carril diagnostico por HU:
   - parsea la HU local con `.pspo-agent/runtime/notion-fallback.sh parse-story-markdown --pretty`
   - sincroniza create/update + cuerpo largo + adjunto con `.pspo-agent/runtime/notion-fallback.sh sync-story-from-markdown --pretty`
   - `sync-story-from-markdown` debe encapsular el carril base `find-story-page` -> `create-story-page` o `update-story-page` -> `upload-and-attach-markdown`
   - recuerda que `sync-story-from-markdown` debe dejar tambien resuelto el equivalente a `.pspo-agent/runtime/notion-fallback.sh upload-and-attach-markdown --pretty`
   - si el `.md` ya estaba adjunto, debe evitar re-subirlo y reportarlo como `attachmentSkips`
   - usa `.pspo-agent/runtime/notion-fallback.sh resolve-user-by-email --pretty` solo si necesitas diagnosticar una asignacion no resuelta
8. Segunda pasada por dependencias:
   - resuelve cada dependencia por `HU-XX`
   - sincroniza relaciones con `.pspo-agent/runtime/notion-fallback.sh sync-story-dependencies-from-markdown --pretty`
   - `sync-story-dependencies-from-markdown` debe terminar delegando en `set-story-dependencies`
   - la propiedad `Bloqueada_por` debe apuntar a las paginas de las HUs previas
   - la propiedad `Bloquea` debe aparecer por la relacion dual
9. Verifica resultado:
   - la pagina existe
   - el cuerpo largo tiene bloques
   - `Documento_MD` tiene el `.md`
   - `Asignado_a` tiene `people` si el email se resolvio
   - `Bloqueada_por` y `Bloquea` reflejan dependencias reales cuando aplica
   - si `unresolvedAssignments` no esta vacio, repórtalo como revision manual pendiente
   - `docs/publish-report.md` existe y resume vision, HUs, asignaciones pendientes y adjuntos reutilizados

### Reglas de negocio en Notion

- El resumen corto vive en propiedades
- El contenido largo vive en el cuerpo
- El `.md` debe quedar adjunto
- Si el usuario existe, la asignacion debe quedar en `people`
- Las dependencias deben quedar en `relation`, no solo en texto
- Si el email no se puede resolver, no mientas: marca la HU como pendiente de revision manual
