## Ruta GitHub

Si el proveedor elegido es `github`, usa esta ruta y NO sigas por la parte de Trello:

### Reglas operativas de la ruta GitHub

- Usa solo `publish-provider.py` y `.pspo-agent/runtime/github-fallback.sh`.
- No uses `find`, `grep`, `sed`, `cat`, `ls` ni inspeccion del repo para "descubrir" el flujo.
- Backend primario: la CLI `gh` autenticada. Si `gh` no esta disponible, el fallback usa `GITHUB_TOKEN` o `GH_TOKEN`.
- Si necesitas recordar los comandos soportados, usa:

```bash
.pspo-agent/runtime/github-fallback.sh help --pretty
```

- Secuencia canonica:

```bash
.pspo-agent/runtime/github-fallback.sh env-status --pretty
.pspo-agent/runtime/github-fallback.sh verify-credentials --pretty
.pspo-agent/runtime/github-fallback.sh create-project --pretty
.pspo-agent/runtime/github-fallback.sh save-project-targets --pretty
```

### Paso G1: Verificar autenticacion y scope `project`

1. Ejecuta `.pspo-agent/runtime/github-fallback.sh env-status --pretty`.
   - Si `authMethod` es `none`, pide al usuario que ejecute `gh auth login` o que defina `GITHUB_TOKEN`/`GH_TOKEN` en `.env`.
2. Ejecuta `.pspo-agent/runtime/github-fallback.sh verify-credentials --pretty`.
   - Si `hasProjectScope` es `false`, indica al usuario que ejecute `gh auth refresh -s project` (o que genere un token con el scope `project`) y vuelve a verificar.
   - No finjas exito.

### Paso G2: Preparar el Project v2 zero-template

Si ya existen `GITHUB_PROJECT_ID` y/o `GITHUB_PROJECT_NUMBER` y siguen siendo validos:

- usalos y muestra un resumen final breve

Si no existen:

- **crea automaticamente** el Project v2 privado con el esquema de campos completo (Status con sus opciones estandar, Prioridad, Talla, Horas, Sprint y Responsable) y con `shortDescription` y `readme` autodocumentados
- no preguntes si quieres crearlo o dejarlo para mas tarde

Para crearlo usa solo el fallback oficial:

```bash
.pspo-agent/runtime/github-fallback.sh create-project --pretty
```

Despues persiste los IDs con:

```bash
.pspo-agent/runtime/github-fallback.sh save-project-targets --pretty
```

El resultado final de GitHub debe dejar:

- autenticacion valida con scope `project`
- `GITHUB_PROJECT_ID`, `GITHUB_PROJECT_NUMBER`, `GITHUB_PROJECT_OWNER` y `GITHUB_PROJECT_URL` persistidos en `.env`

Solo si el proveedor elegido es `trello`, continua con los pasos 1-4 de abajo.

Para las URLs exactas de Trello, las validaciones de formato de credenciales y los errores comunes de cada paso, lee el fichero `steps.md` de esta skill.
