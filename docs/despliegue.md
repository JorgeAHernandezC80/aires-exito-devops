# Despliegue del reporte en Render

El reporte se genera como sitio estático a partir del CSV guardado en el repositorio. Render sirve
el HTML y los archivos descargables; no se necesita un servidor web ni una base de datos. El
Blueprint [`render.yaml`](../render.yaml) define el servicio y GitHub Actions controla cuándo se
solicita un despliegue.

## Flujo CI/CD

```mermaid
flowchart LR
    A[Pull request o push a main] --> B[CI: Ruff y pytest]
    B -->|falla| X[No se despliega]
    B -->|pasa y se fusiona| C[Deploy: pytest + generar reporte]
    C --> D[POST al Deploy Hook]
    D --> E[Render construye con render.yaml]
    E --> F[Sitio estático en onrender.com]
```

El workflow [`ci.yml`](../.github/workflows/ci.yml) ejecuta Ruff y las pruebas. El workflow
[`deploy.yml`](../.github/workflows/deploy.yml) vuelve a ejecutar `pytest`, genera el reporte en
`_site/` y verifica que existan `index.html`, `datos.csv` y gráficos SVG. Solo si todo pasa, envía
una petición `POST` al hook. Render vuelve a construir el sitio desde el commit del repositorio con
el comando declarado en `render.yaml`. El HTTP 2xx confirma que Render recibió la solicitud, no
que el build ya terminó; el estado final se consulta en el Dashboard de Render.

## Configuración inicial de Render

1. Inicia sesión en [Render](https://dashboard.render.com/) y crea un **Blueprint** desde el
   repositorio `JorgeAHernandezC80/aires-exito-devops`, seleccionando la rama `main` y el archivo
   `render.yaml`.
2. Revisa y crea el servicio `aires-exito-reporte`. Es un **Static Site** (`runtime: static`), con
   el build `python -m pip install . && python -m aires_exito reporte --salida _site` y directorio
   publicado `./_site`. Render entrega la URL pública `*.onrender.com` al terminar el primer
   despliegue.
3. En el servicio, abre **Settings → Deploy Hook**, crea un hook (por ejemplo, `GitHub Actions`) y
   copia la URL generada. Trátala como una contraseña: quien la tenga puede solicitar despliegues.
   No la pegues en el repositorio, en `render.yaml`, en documentación, ni en logs.

`autoDeployTrigger: 'off'` desactiva los despliegues automáticos al detectar cambios en Git. Así el
único disparador de despliegues posteriores es el workflow, después de pasar las pruebas.

## Configurar el secret de GitHub

En el repositorio de GitHub:

1. Ve a **Settings → Secrets and variables → Actions**.
2. Selecciona **New repository secret**.
3. Usa exactamente `RENDER_DEPLOY_HOOK_URL` como nombre y pega la URL del hook copiada desde
   Render como valor.
4. Guarda el secret. No es necesario crear variables adicionales ni añadir el hook a Render como
   variable de entorno.

El workflow expone el secret únicamente al paso de despliegue, lo enmascara en los logs y no
imprime la URL. Si falta, el workflow informa que debe configurarse y falla antes de contactar
Render.

## Desplegar y comprobar

- Cada merge que actualice `main` dispara `ci.yml` y, si el CI pasa, `deploy.yml`.
- Para solicitar el despliegue manualmente, abre **Actions → Deploy (Render) → Run workflow**
  y selecciona `main`.
- Revisa el resultado del job **Solicitar despliegue en Render** en Actions y el build/deploy
  correspondiente en el Dashboard de Render. La URL del sitio se muestra en el servicio de Render.

El servicio no se puede desplegar realmente hasta completar la configuración inicial en Render y
guardar el secret anterior. Una vez configurados, los despliegues posteriores quedan automatizados.

## Compatibilidad local

El comando actual sigue siendo válido y genera el mismo sitio local:

```bash
python -m aires_exito reporte
```

Para validar la carpeta publicada igual que el pipeline:

```bash
python -m aires_exito reporte --salida _site
```
