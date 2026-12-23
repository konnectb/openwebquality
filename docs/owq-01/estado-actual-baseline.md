# OWQ-01 — Estado actual / baseline de OpenWebQuality

Fecha de lectura: 2026-12-23 (12:20 PST aprox.). Solo lectura: no se modificó
ningún repositorio (ni GitHub ni copias locales).
Fuentes: previos en `workspace/konnect-caso-exito/`, copias locales en
`workspace/openwebquality-work/{repo,csp-fix}`, y GitHub vía conector
(cuenta `konnectb`): `search_repositories`, `list_commits`,
`list_pull_requests`, `list_issues`, `get_file_contents` en `main`, más la
página pública de la release v0.1.0.

## 1. Repositorio GitHub — estado

- Repo público: `konnectb/openwebquality`
  (https://github.com/konnectb/openwebquality), Python, MIT, rama por
  defecto `main`, no archivado, no fork. Creado 2026-12-21.
- Descripción: "Reproducible, evidence-backed web quality and AI-search
  readiness audits: CLI, GitHub Action, SARIF, Lighthouse median runs."
- Topics: accessibility, aeo, ai-search, geo, github-action, lighthouse,
  python, sarif, seo, web-quality.
- **Adopción: 0 stars, 0 forks, 0 issues abiertos** (búsqueda GitHub
  2026-12-23; el `updated_at` del índice de búsqueda va atrasado —
  2026-12-21 — frente a los commits reales del 2026-12-23).
- Repo hermano privado: `konnectb/openwebquality-action-smoke` (consumer
  de humo de la Action v0.1.0).
- **HEAD de `main`: `4cff9d5`** (2026-12-23T19:57:53Z) —
  "merge: CSP directive-aware rule (PR #5)".
- PRs: 5 en total, **todos merged, ninguno abierto**:
  | PR | Qué | Merge |
  |---|---|---|
  | #1 | Módulo Social/Meta (7ª dimensión) + hreflang case-insensitive | 2026-12-23 17:08Z (`583733d`) |
  | #2 | Fase 1: entidad/sameAs + validadores de perfiles declarados | 2026-12-23 17:21Z (`55b1696`) |
  | #3 | Workflow semanal self-audit de konnectb.com (dom. 15:00 UTC) | 2026-12-23 17:45Z (`3fb64c4`) |
  | #4 | Backlink editorial "Built by Konnect" → konnectb.com | 2026-12-23 18:48Z (`a24c5f8`) |
  | #5 | `sec_csp_weak` consciente de directivas (style-only = info) | 2026-12-23 19:57Z (`4cff9d5`) |
- Issues abiertos: **0**.
- Sitio de documentación GitHub Pages desde `site/` (demo example.com,
  beta, guía de instalación), según HANDOFF/CHANGELOG en main.

## 2. Versión y releases

- **Única release publicada: `v0.1.0`** (2026-12-21, tag sobre
  `d32b4ac`, CI verde según HANDOFF; verificada hoy en la página pública
  de la release: wheel instalable desde GitHub Releases, 6 módulos,
  77 tests offline en ese corte).
- `pyproject.toml` en main sigue en **version 0.1.0**, Python ≥3.12,
  dependencias `httpx` + `beautifulsoup4`; dev: pytest + ruff.
  Clasificador: Development Status 3 - Alpha.
- Todo lo mergeado el 2026-12-23 (Social/Meta, Fase 1 entidad, self-audit,
  backlink, CSP) vive en **CHANGELOG [Unreleased]**: no hay release
  v0.2.0 ni tag nuevo. Quien instala la release v0.1.0 **no** recibe el
  módulo Social/Meta ni los validadores de perfiles.
- **Sin PyPI ni npm** (declarado en la propia release y en CHANGELOG:
  "PyPI and npm publication are not part of v0.1.0"). Instalación hoy:
  wheel de la release o desde fuente; cobertura completa
  (Playwright/axe/Lighthouse) exige checkout + `npm install`.
- `HANDOFF.md` en main quedó fechado 2026-12-21 (describe v0.1.0 y
  "six dimensions"): está desactualizado frente a main actual (7
  dimensiones). Pendiente de refrescar en la próxima fase.

## 3. Módulos (main actual)

7 dimensiones con pesos que suman 100% (`docs/scoring.md`):

| Módulo | Archivo | Peso | Notas |
|---|---|---|---|
| Technical SEO | `checks/technical_seo.py` | 0.20 | title/meta/H1/canonical/hreflang/robots/sitemap/enlaces rotos |
| AI Search Readiness | `checks/ai_readiness.py` | 0.18 | robots por bot IA, sondas en vivo, llms.txt, JS vs servido; readiness ≠ visibilidad |
| Structured Data | `checks/structured_data.py` | 0.10 | JSON-LD válido, tipos recomendados, campos requeridos |
| Social / Meta | `checks/social_meta.py` + `checks/entity.py` + `profiles.py` | 0.12 | OG/Twitter/locale/imagen OG acotada, fb:app_id, triangulación declared/visible/sameAs (FB, IG, TikTok, YouTube, WhatsApp, Maps, LinkedIn, X); perfiles nunca se descargan |
| Accessibility | `checks/accessibility.py` | 0.14 | estático + axe-core opcional (Playwright) |
| Performance | `checks/performance.py` | 0.16 | Lighthouse móvil opcional, mediana `--lighthouse-runs 1-5` |
| Basic Security | `checks/security.py` | 0.10 | headers/CSP por directivas; revisión de configuración, no pentest |

Infraestructura: `cli.py`, `audit.py`, `crawler.py` (same-origin acotado
1–25 págs., SSRF en cada redirect, robots respetado, sonda og:image
acotada), `robots.py`, `scoring.py` (penalizaciones critical 30/high
18/medium 9/low 4/info 0; parciales y NOT_RUN excluidos del score,
cobertura explícita), `config.py`, `models.py`, `security.py`,
`tools.py` + `node/{render,axe,lighthouse}.mjs` (Playwright 1.62.1,
axe-core 4.14.1, Lighthouse 13.9.0; degradan a NOT_RUN honesto),
`report/render.py` (HTML autocontenido, JSON schema 1.0, Markdown,
SARIF 2.1.0), `--compare` baseline + gate `--fail-on`, `action.yml`
(GitHub Action compuesta). Reglas con IDs estables en `docs/rules.md`
(60 IDs documentados en v0.1.0 + los sociales/entidad de Unreleased).

## 4. Tests

- Evolución verificada en cuerpos de PR: 77 (v0.1.0) → 84 (PR #1) →
  110 (PR #2) → **114 passed (PR #5, HEAD actual)**, ruff limpio,
  `node --check` OK, wheel construye. Tests offline (fixtures locales +
  servidor loopback, sin red externa).
- Archivos: `tests/test_checks.py`, `test_crawler_cli.py`,
  `test_profiles_entity.py`, `test_robots.py`, `test_scoring_report.py`,
  `test_security.py`, `test_tools.py` (+ `conftest.py`, fixtures
  `good.html`/`issues.html`).
- Nota de conteo: en las copias locales hay 79 funciones `test_*`
  (`repo/`) y 83 (`csp-fix/`); pytest reporta 110/114 por parametrización.
  La copia local `repo/` es anterior al fix CSP; `csp-fix/` difiere solo
  en `checks/security.py` (+tests) y corresponde al PR #5 ya mergeado.

## 5. Laboratorio Konnect — baseline del caso de éxito

De los previos en `workspace/konnect-caso-exito/` (no re-medido hoy):

- **Base social 2026-12-22** (`metricas-base-2026-12-22.md`): Instagram
  @konnectbusa 200 seguidores / 25 posts / 0 views / 4 profile visits
  (30d); Facebook @konnectbusa 39 seguidores / 0 views / 10 visitas
  (28d); YouTube sin canal.
- **Score konnectb.com** (`openwebquality-experimento-konnect.md`):
  espejo local crudo 72 → 74 → **78/100 (C, cobertura 57%, 4/7 módulos)**
  el 2026-12-23 tras CSP nonce + backlink + GBP; equivalente en vivo
  estimado **~95/100 (A)** sobre módulos completados (SEO 100, SD 91 —
  falta `address` intencional, negocio de área de servicio —, Social/Meta
  91, Seguridad 96 pre-fix CSP; con el fix de PR #5 el `style-src
  'unsafe-inline'` pasa a info). Es estimación documentada, no score
  emitido contra el dominio en vivo: la protección SSRF bloquea auditar
  konnectb.com desde este entorno y se usa espejo fiel.
- Reporte crudo: `diagnostico-post-csp-2026-12-23/report.{md,json,html}`;
  muestra cliente: `reporte-diagnostico-konnect-2026-12-23.html`.
- **Lighthouse móvil 2026-12-23** (`lighthouse-2026-12-23/`): EN
  Perf 86 / A11y 97 / BP 100 / SEO 92; ES 83 / 97 / 100 / 100. LCP
  1.8–2.0 s, CLS 0, TBT 530–640 ms (principal lastre).
- Hallazgos abiertos del laboratorio: sonda og:image
  `https://konnectb.com/api/og/en` respondió 503 desde la red de
  auditoría (verificar en Sharing Debugger antes de concluir);
  `fb:app_id`/`twitter:site` ausentes (info); WhatsApp visible sin
  declarar en perfiles (info); sin Search Console conectado → sin
  impresiones/clics/posiciones (readiness ≠ rankings).
- Roadmap vigente (`openwebquality-super-herramienta-roadmap.md`):
  Fase 0 (Meta+hreflang) ✅, Fase 1 (entidad/sameAs) ✅ mergeada;
  siguen Fase 2 crawler multi-página, Fase 3 Google Local, Fase 4
  reporte cliente ES/EN + `--compare`, Fase 5 distribución
  (PyPI/Marketplace/beta 5–10), Fase 6 APIs con autorización del dueño.
  Regla legal (`crawling-legal-implementacion.md`): permiso del dueño +
  APIs oficiales + robots.txt; sin scraping de perfiles ni promesas de
  rankings/ventas.

## 6. Brechas / riesgos para la siguiente fase

1. **Unreleased sin release**: lo mejor del producto (Social/Meta,
   entidad) no está en la release instalable; decidir v0.2.0 (con
   autorización de Luis) antes de beta/PyPI.
2. **Distribución cero**: 0 stars/forks, sin PyPI, Action sin listar en
   Marketplace; la beta 5–10 sigue sin ejecutar.
3. **Cobertura por defecto**: instalación simple deja Performance/
   Accesibilidad/AI parciales en NOT_RUN (score con cobertura <100%);
   el espejo del laboratorio salió 57%.
4. **Docs desfasadas**: HANDOFF (2026-12-21, 6 dimensiones) y sitio
   Pages describen v0.1.0; README ya enlaza a Konnect (PR #4).
5. **Medición**: self-audit semanal ya en main (dom. 15:00 UTC) —
   verificar primera corrida; Search Console sigue sin conectar.
6. Nada de esto se tocó hoy: baseline de solo lectura para OWQ-01.
