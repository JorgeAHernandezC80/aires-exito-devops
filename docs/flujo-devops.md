# Cómo funciona el flujo DevOps del proyecto

## 1. Ramas: GitHub Flow

La única rama que se queda para siempre es `main`, y la idea es que siempre esté lista para
publicarse. Todo lo demás lo hacemos en ramas cortas, y el prefijo dice para qué es cada una:

| Prefijo | Para qué la usamos | Ejemplos de este repo |
|---|---|---|
| `feature/` | algo nuevo | `feature/modularizar-scraper`, `feature/reporte-web` |
| `fix/` | arreglar un error | `fix/parser-nombre-vendedor`, `fix/normalizar-marcas-btu` |
| `test/` | pruebas | `test/pruebas-unitarias` |
| `ci/`, `cd/` | el pipeline | `ci/github-actions`, `cd/render` |
| `docs/` | documentación | `docs/readme-flujo-devops` |

Para los mensajes de commit usamos la convención *Conventional Commits* (`feat:`, `fix:`, `test:`,
`ci:`, `data:`, `docs:`, `refactor:`). Así, mirando el historial, se entiende rápido qué tipo de
cambio fue cada uno.

## 2. Qué pasa con cada cambio

```mermaid
flowchart LR
    A[git switch -c fix/...] --> B[prueba en rojo]
    B --> C[corrección + prueba en verde]
    C --> D[git push]
    D --> E{CI: ruff + pytest<br/>3.11–3.14}
    E -- falla --> C
    E -- pasa --> F[Pull request + revisión]
    F --> G[merge a main]
    G --> H{Deploy: pytest + reporte}
    H -- pasa --> I[Deploy Hook]
    I --> J[Render construye y publica el sitio estático]
```

1. **Rama**: `git switch -c fix/<tema>` desde un `main` actualizado.
2. **Primero la prueba**: escribimos una prueba que muestre el error (en rojo) y después lo arreglamos
   hasta que pase.
3. **Pull request o push a `main`**: dispara `ci.yml`, que corre ruff y pytest en Python 3.11–3.14
   y pide mínimo 85 % de cobertura. Un push a una rama sin PR no dispara CI.
4. **Pull request**: tiene una plantilla en `.github/pull_request_template.md`. Solo lo fusionamos si
   el CI salió en verde.
5. **Merge a main**: esto dispara `deploy.yml`, que vuelve a correr las pruebas, valida el reporte
   y solicita el despliegue en Render mediante el secret `RENDER_DEPLOY_HOOK_URL`.

## 3. Los pipelines

| Workflow | Cuándo corre | Qué hace |
|---|---|---|
| `ci.yml` | push a `main`, PR o manual | `ruff check`, `ruff format --check`, `pytest --cov` en Python 3.11–3.14 y guarda `coverage.xml` |
| `deploy.yml` | push a `main` o manual desde `main` | pytest → generar/verificar reporte → Deploy Hook de Render |
| `actualizar-datos.yml` | lunes 06:17 (hora Colombia), o a mano | scraping con Selenium → `validar` → `limpiar` → PR automático con los datos |
| Dependabot | cada mes | abre PRs para actualizar las acciones y las dependencias |

Las pruebas no necesitan internet ni Chrome. El scraper recibe una función
`obtener_html(pagina)`: en producción usa Selenium y en las pruebas lee HTML guardado.

## 4. El conflicto de merge

`fix/normalizar-marcas-btu` y `feature/categoria-producto` salieron del mismo commit de `main`,
como pasa cuando dos integrantes del grupo trabajan al tiempo, y las dos tocaron `limpieza.py` y
`tests/test_limpieza_analisis.py`. Git pudo unir solo `limpieza.py` porque los cambios estaban en
partes distintas, pero en las pruebas sí hubo conflicto: las dos ramas cambiaron la misma línea
de `import` y agregaron pruebas al final del archivo. Lo resolvimos juntando los imports y dejando
las pruebas de las dos ramas. En el mensaje del commit de merge quedó explicado.

## 5. Lo que hay que configurar en GitHub y Render

- Crear el sitio desde `render.yaml` y añadir su Deploy Hook como secret
  `RENDER_DEPLOY_HOOK_URL` en *Settings → Secrets and variables → Actions*.
- Los pasos completos para configurar Render, el secret y el primer despliegue están en
  [despliegue.md](despliegue.md).
- *Settings → Actions → General → Workflow permissions*: marcar
  "Allow GitHub Actions to create and approve pull requests" (solo lo necesita
  `actualizar-datos.yml`).
- *Settings → Rules → Rulesets* → ruleset **proteccion-main** (activo desde el 22 de noviembre de
  2026), aplicado a la rama por defecto (`main`), sin excepciones (*Bypass list* vacía):

  | Regla | Efecto |
  |---|---|
  | Require a pull request before merging (0 aprobaciones) | Nadie puede subir cambios directo a `main`; todo entra por PR |
  | Require status checks to pass | No se puede fusionar si falla `Lint (ruff)` o alguna de las `Pruebas (Python 3.11 a 3.14)` |
  | Block force pushes | Nadie puede reescribir el historial de `main` |
  | Restrict deletions | Nadie puede borrar `main` |

  Las aprobaciones están en 0 porque el proyecto lo mantiene una sola persona y GitHub no deja
  aprobar el propio PR; la revisión la hace el CI.

  ![Ruleset proteccion-main aplicado a main](img/06-ruleset-main.png)

  ![Reglas y checks requeridos del ruleset](img/06b-ruleset-reglas.png)

  Prueba de que funciona: un push directo a `main` es rechazado.

  ```text
  remote: error: GH013: Repository rule violations found for refs/heads/main.
  remote: - Changes must be made through a pull request.
   ! [remote rejected] main -> main (push declined due to repository rule violations)
  ```
