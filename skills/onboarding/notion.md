## Ruta Notion

Si el proveedor elegido es `notion`, usa esta ruta y NO sigas por la parte de Trello:

### Reglas operativas de la ruta Notion

- Usa solo `publish-provider.py` y `.pspo-agent/runtime/notion-fallback.sh`.
- No uses `find`, `grep`, `sed`, `cat`, `ls` ni inspeccion del repo para "descubrir" el flujo.
- Si necesitas recordar los comandos soportados, usa:

```bash
.pspo-agent/runtime/notion-fallback.sh help --pretty
```

- Secuencia canonica:

```bash
.pspo-agent/runtime/notion-fallback.sh env-status --pretty
.pspo-agent/runtime/notion-fallback.sh verify-credentials --pretty
.pspo-agent/runtime/notion-fallback.sh retrieve-page "$NOTION_PARENT_PAGE_ID" --pretty
.pspo-agent/runtime/notion-fallback.sh create-project --pretty
.pspo-agent/runtime/notion-fallback.sh save-project-targets --pretty
```

### Paso N1: Obtener o confirmar token

- Si `NOTION_TOKEN` ya existe, no lo pidas otra vez.
- Si falta, pide al usuario el token de integracion interna.
- Guardalo en `.env`, manten permisos `600` y verifica `.gitignore`.

### Paso N2: Obtener o confirmar pagina padre

- Si `NOTION_PARENT_PAGE_ID` ya existe, no lo pidas otra vez.
- Si falta, pide al usuario la URL completa de la pagina padre y extrae el ID.
- Guarda `NOTION_PARENT_PAGE_ID` en `.env`.

### Paso N3: Verificar acceso real

1. Ejecuta `.pspo-agent/runtime/notion-fallback.sh verify-credentials --pretty`
2. Ejecuta `.pspo-agent/runtime/notion-fallback.sh retrieve-page {NOTION_PARENT_PAGE_ID} --pretty`

Si falla cualquiera:

- informa al usuario de que la integracion debe estar conectada a la pagina
- no finjas exito

### Paso N4: Preparar destino zero-template

Si ya existen `NOTION_PROJECT_PAGE_ID` y/o `NOTION_DATABASE_ID` y siguen siendo validos:

- usalos
- muestra un resumen final breve

Si no existen:

- **crea automaticamente** la estructura zero-template
- no preguntes si quieres crearla o dejarla para mas tarde
- solo contempla reutilizar IDs existentes si el usuario ya los proporciono de forma explicita o si ya estaban en `.env`

Regla fuerte:

- Si `NOTION_TOKEN` y `NOTION_PARENT_PAGE_ID` son validos y faltan `NOTION_PROJECT_PAGE_ID` y `NOTION_DATABASE_ID`, la siguiente accion valida es **crear** la estructura. No cierres el onboarding con una pregunta abierta.

Para crearla usa solo el fallback oficial:

```bash
.pspo-agent/runtime/notion-fallback.sh create-project --pretty
```

Despues persiste los IDs con:

```bash
.pspo-agent/runtime/notion-fallback.sh save-project-targets --pretty
```

El resultado final de Notion debe dejar:

- token valido
- pagina padre accesible
- `NOTION_PROJECT_PAGE_ID` y `NOTION_DATABASE_ID` si la estructura ya se creo
