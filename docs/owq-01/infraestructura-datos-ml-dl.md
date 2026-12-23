# OWQ-01 — Infraestructura de datos para ML/DL futuro

**Fecha:** 2026-12-23  
**Estado:** diseño. No implementado, no entrenado, sin cambios en repositorios.  
**Alcance:** OpenWebQuality (OWQ) como auditor SEO/social/Google/Meta; Konnect como laboratorio y primer caso.  
**Presupuesto asumido:** $0 adicional. Todo local, open source y reversible.

> **Decisión principal:** hoy no se entrena ningún modelo ML/DL. Se construye
> primero la capacidad de guardar auditorías comparables, con consentimiento,
> privacidad y linaje. El valor inmediato está en reglas explicables, series
> antes/después y estadística descriptiva. Un modelo sin datos independientes
> ni etiquetas fiables solo aprendería a repetir el score que ya calculan las
> reglas, con apariencia de inteligencia y sin evidencia nueva.

---

## 1. Objetivos y no-objetivos

### Objetivos

1. Que cada auditoría futura sea reproducible: mismos inputs + misma versión
   de herramienta/reglas ⇒ mismo resultado, o diferencia explicada.
2. Poder comparar un sitio consigo mismo en el tiempo (antes/después) y, solo
   con consentimiento y anonimización, comparar patrones entre negocios.
3. Dejar una base limpia para, algún día, priorizar hallazgos por impacto
   observado — no para prometer rankings, clientes ni ventas.
4. Separar con nitidez: dato crudo, dato normalizado, features, etiquetas y
   predicciones. Nunca mezclarlos en una sola tabla “para ML”.
5. Cumplir la regla de oro ya definida en el roadmap: solo sitio propio,
   perfiles declarados por el dueño y endpoints públicos oficiales; nada de
   scraping de perfiles sociales ni datos personales de terceros.

### No-objetivos (explícitos)

- No entrenar DL, no fine-tunear LLMs con datos de clientes, no embeddings de
  contenido de clientes en esta fase.
- No montar un data warehouse en la nube, ni Kafka, ni vector DB, ni MLOps.
- No recolectar datos “por si acaso”: cada campo debe tener un uso declarado.
- No convertir el score de OWQ en etiqueta de entrenamiento de sí mismo.
- No usar datos de un cliente para beneficiar a otro sin consentimiento
  específico y anonimización verificable.

---

## 2. Qué datos existen hoy y cuáles no

| Fuente | Hoy | Uso permitido | Nota |
|---|---|---|---|
| Auditoría OWQ de konnectb.com (espejo local + verificaciones en vivo) | Sí, pocas corridas | Laboratorio, regresión, caso de éxito | 1 solo dominio: no es dataset de entrenamiento |
| Hallazgos por regla, scores por dimensión, cobertura | Sí | Serie temporal del propio sitio | Coverage <100% debe viajar siempre con el score |
| Perfiles declarados (@konnectbusa FB/IG) | Sí, declarados | Validación de consistencia/sameAs | No leer interior de perfiles |
| Search Console (impresiones/clics/posición) | No conectado | Futuro, solo con autorización del dueño | Sería la primera etiqueta externa real |
| Formularios/llamadas/WhatsApp por cliente | Parcial, manual | Futuro, con consentimiento y minimización | Resultado comercial ≠ causado por la auditoría |
| Beta 5–10 negocios | Aún no | Feedback + diversidad inicial | Sigue siendo N insuficiente para ML |
| Datos de terceros scrapeados | No | **Prohibido** | Términos de plataforma + confianza |

Conclusión: hoy hay **un laboratorio**, no un dataset. La infraestructura debe
servir primero para no perder comparabilidad cuando lleguen los primeros
10, 50 y 500 sitios.

---

## 3. Arquitectura por capas

```
[OWQ audit] ──► RAW (inmutable) ──► SILVER (normalizado) ──► GOLD (features/etiquetas)
                     │                      │                        │
                JSON + manifest        SQLite (operación)      Parquet (dataset)
                     │                      │                        │
                     └────────────── lineage en cada capa ───────────┘
                                            │
                                   DuckDB (análisis local
                                   sobre SQLite/Parquet)
```

### 3.1 RAW / Bronze — evidencia inmutable

- Salida original de cada corrida, tal cual: `report.json`, más un
  `manifest.json` (ver §7).
- Nunca se edita. Si hay un error, se genera una corrida nueva y se marca la
  anterior como `superseded`, no se reescribe la historia.
- No guardar HTML completo por defecto: es pesado, puede contener datos
  personales incrustados y envejece mal. Guardar hash del HTML, tamaño,
  headers relevantes y extractos mínimos de evidencia por hallazgo
  (p. ej. el valor de `og:locale` encontrado). HTML completo solo con
  consentimiento explícito, retención corta y fuera del dataset ML.

### 3.2 SILVER — normalizado y consultable

- Tablas relacionales (§5) en **SQLite**: una fila por corrida, página,
  hallazgo y score. Es la fuente para reportes, `--compare` y series.
- Toda transformación RAW→SILVER lleva `transform_version`; re-procesar RAW
  con una versión nueva crea filas nuevas o una base nueva, nunca pisa sin
  dejar rastro.

### 3.3 GOLD — features y etiquetas (futuro, vacío por ahora)

- Solo se materializa cuando exista una pregunta concreta y etiquetas
  externas. Formato **Parquet** particionado, generado desde SILVER por un
  script versionado, con su propia *dataset card* (§7.3).
- GOLD nunca es fuente de verdad: si se borra, se regenera desde SILVER+RAW.

### 3.4 Análisis

- **DuckDB** como motor de consulta analítica local: lee Parquet (y SQLite
  vía extensión) sin servidor, ideal para agregados, cohortes y chequeos de
  calidad. No es almacén operacional ni multi-usuario.

---

## 4. Decisión de almacenamiento: SQLite + DuckDB + Parquet

| Criterio | SQLite | DuckDB | Parquet |
|---|---|---|---|
| Rol | Operación local, escritura transaccional | Análisis ad-hoc local | Archivo/dataset columnar |
| Instalación | Stdlib de Python (`sqlite3`), $0 | Paquete opcional (`pip install duckdb`) | Vía DuckDB/pyarrow, extra opcional |
| Concurrencia | 1 escritor, muchos lectores (WAL) | Proceso único | Archivos inmutables |
| Ideal para | Corridas, hallazgos, compare, CLI | Agregados, QA, exploración | Snapshots versionados para ML futuro |
| Límite práctico | ~GBs, un solo host | RAM/disco local | No actualizable fila a fila |
| Riesgo | Nada que operar | Dependencia extra si se exige | Fragmentación si se particiona mal |

**Reglas de uso:**

1. **SQLite es el único almacén obligatorio** y debe funcionar sin instalar
   nada: OWQ sigue siendo útil offline y con presupuesto $0.
2. **DuckDB y Parquet son extras opcionales** (`openwebquality[analytics]`),
   nunca requisito para auditar. Si no están, la auditoría no falla.
3. **Nada de Postgres/cloud todavía.** Se reconsidera solo si aparece un
   servicio multi-usuario real con clientes pagando y necesidad de escritura
   concurrente; migrar SQLite→Postgres con este esquema es mecánico.
4. Un archivo SQLite por espacio de trabajo/cliente, no una base global con
   todos los clientes mezclados: facilita borrado, entrega y aislamiento.
   La vista agregada anonimizada, si algún día existe, es un artefacto
   separado y derivado, no la base operacional.

### Layout en disco propuesto

```
~/.openwebquality/                 # o --data-dir explícito; nunca en el repo
  konnectb.com/
    raw/
      2026-12-23T11-48-00Z_<run_id>/
        report.json
        manifest.json
    owq.sqlite3
    exports/
      findings_2026-12-23.parquet  # solo bajo demanda
  _datasets/                       # GOLD futuro, anonimizado
    owq_features_v1/
      dataset_card.md
      part-000.parquet
```

- Los datos de clientes **no van a GitHub** (ni al repo público de OWQ ni a
  repos privados “por comodidad”). Solo código, esquema y fixtures sintéticos.
- Rutas con fecha UTC + `run_id` corto; nada de nombres de cliente en rutas
  compartibles si se puede evitar (usar ID interno).

---

## 5. Esquema versionado

### 5.1 Versionado (cuatro versiones distintas, no confundirlas)

| Versión | Qué identifica | Ejemplo |
|---|---|---|
| `schema_version` | Forma de las tablas/JSON (semver) | `1.0.0` |
| `tool_version` | Versión de OWQ que auditó | `0.1.0` + commit git |
| `ruleset_version` | Conjunto de reglas y pesos de score | `2026-12-23` o hash |
| `transform_version` | Código RAW→SILVER / SILVER→GOLD | `silver-1.2.0` |

- Cambios compatibles (añadir columna nullable, tabla nueva): minor.
- Cambios incompatibles (renombrar, cambiar tipo/semántica): major, con
  migración escrita y probada contra fixtures de la versión anterior.
- Cada fila lleva las versiones que la produjeron; comparar scores entre
  `ruleset_version` distintos exige aviso explícito en el reporte
  (“la regla cambió, no solo el sitio”).
- Migraciones SQLite numeradas e idempotentes (`migrations/0001_*.sql`),
  aplicadas con transacción y registro en tabla `schema_migrations`.

### 5.2 Tablas SILVER (v1, propuesta)

```sql
CREATE TABLE audit_run (
  run_id            TEXT PRIMARY KEY,        -- UUIDv7/ULID ordenable
  site_id           TEXT NOT NULL,           -- ID interno, no el dominio en claro en exports
  started_at_utc    TEXT NOT NULL,           -- ISO-8601 UTC
  finished_at_utc   TEXT,
  status            TEXT NOT NULL,           -- ok | partial | failed | superseded
  tool_version      TEXT NOT NULL,
  tool_commit       TEXT,
  ruleset_version   TEXT NOT NULL,
  schema_version    TEXT NOT NULL,
  config_hash       TEXT NOT NULL,           -- hash de owq.toml usado
  input_hash        TEXT NOT NULL,           -- hash de inputs (URLs, perfiles declarados)
  raw_report_hash   TEXT NOT NULL,           -- sha256 de report.json
  coverage_pct      REAL,                    -- 0-100, siempre junto al score
  overall_score     REAL,
  consent_tier      TEXT NOT NULL            -- ver §6.2
);

CREATE TABLE site (
  site_id           TEXT PRIMARY KEY,
  domain_hash        TEXT NOT NULL,           -- HMAC, ver §6.3
  domain_display    TEXT,                    -- solo local, nunca en GOLD/exports
  business_type     TEXT,                    -- categoría gruesa, opcional
  locale_primary    TEXT,                    -- en | es | ...
  created_at_utc    TEXT NOT NULL
);

CREATE TABLE page_snapshot (
  run_id            TEXT NOT NULL REFERENCES audit_run(run_id),
  url_path          TEXT NOT NULL,           -- path, sin query con datos personales
  status_code       INTEGER,
  content_hash      TEXT,                    -- sha256 del HTML, no el HTML
  bytes             INTEGER,
  title_len         INTEGER,
  PRIMARY KEY (run_id, url_path)
);

CREATE TABLE finding (
  run_id            TEXT NOT NULL REFERENCES audit_run(run_id),
  rule_id           TEXT NOT NULL,           -- p. ej. ai_llms_txt_missing
  dimension         TEXT NOT NULL,           -- seo | social_meta | local | ...
  severity          TEXT NOT NULL,           -- info | low | medium | high
  status            TEXT NOT NULL,           -- pass | fail | not_run | not_verifiable
  evidence_json     TEXT,                    -- mínimo y sin PII, ver §6.1
  PRIMARY KEY (run_id, rule_id, /* + url_path si aplica */)
);

CREATE TABLE dimension_score (
  run_id            TEXT NOT NULL REFERENCES audit_run(run_id),
  dimension         TEXT NOT NULL,
  score             REAL,                    -- NULL si NOT_RUN, nunca 0 disfrazado
  coverage_pct      REAL NOT NULL,
  PRIMARY KEY (run_id, dimension)
);

CREATE TABLE declared_profile (
  site_id           TEXT NOT NULL REFERENCES site(site_id),
  platform          TEXT NOT NULL,           -- facebook | instagram | tiktok | youtube | gbp | whatsapp
  handle_hash       TEXT,                    -- HMAC; handle en claro solo local si hace falta
  declared_by       TEXT NOT NULL,           -- owner_config | site_sameas | site_link
  first_seen_utc    TEXT NOT NULL,
  last_seen_utc     TEXT NOT NULL,
  PRIMARY KEY (site_id, platform, handle_hash)
);
```

Tablas futuras (diseñadas, **no** crear hasta que exista la fuente):

```sql
-- outcome_event: solo con autorización del dueño (Search Console, formularios)
--   run_id/site_id, period_start, period_end, metric (impressions|clicks|calls|forms),
--   value, source (gsc_api|manual|form), consent_ref, ingested_at_utc
-- dataset_snapshot: id, created_at, schema/feature/label versions, row_count,
--   site_count, date_range, filters_json, card_path, content_hash
-- feature_definition / label_definition: nombre, descripción, tipo, ventana
--   temporal, leakage_notes, owner, version
```

### 5.3 Invariantes de calidad (tests, no buenas intenciones)

- `status='not_run'` ⇒ `score IS NULL`; cobertura siempre presente.
- Todo `finding.rule_id` existe en el registro de reglas de ese
  `ruleset_version`; reglas retiradas se marcan, no se borran del histórico.
- Sin filas huérfanas (FK activadas), sin timestamps sin zona horaria,
  sin URLs con tokens/query sensibles (se limpia antes de guardar).
- Reingerir el mismo RAW dos veces = mismo SILVER (idempotencia por hash).
- Fixtures sintéticos por versión de esquema en el repo; ningún dato real
  de cliente en tests.

---

## 6. Privacidad y consentimiento

Esto es diseño técnico, no asesoría legal. Antes de ofrecerlo a clientes,
revisar términos/privacidad con criterio profesional si el negocio crece.

### 6.1 Minimización por defecto

- **No guardar:** contraseñas/tokens, cookies, HTML completo por defecto,
  contenido de DMs, datos de visitantes, IPs, emails/teléfonos de terceros,
  reseñas raspadas, ni nada del interior de perfiles sociales.
- **Evidencia mínima:** el valor técnico que prueba el hallazgo
  (`og:locale="en"`), truncado y sin PII. Si la evidencia pudiera contener
  datos personales, se guarda solo su hash + longitud.
- URLs: guardar path; descartar query strings salvo parámetros técnicos
  inocuos en lista blanca.

### 6.2 Niveles de consentimiento (`consent_tier`)

| Nivel | Significado | Uso permitido |
|---|---|---|
| `local_only` (defecto) | Auditoría para ese negocio | Reporte y compare de ese negocio |
| `case_study` | Permiso de contar el caso | Antes/después identificado, como Konnect |
| `aggregate_anon` | Permiso de uso agregado anónimo | Estadísticas entre negocios, sin identificar |
| `ml_training` | Permiso específico futuro | Inclusión en GOLD/entrenamiento, revocable |

- Subir de nivel exige acción explícita del dueño, registrada con fecha y
  texto aceptado. Bajar de nivel (revocar) debe propagar: fuera de GOLD y
  de futuros datasets; los snapshots ya publicados se documentan en la
  dataset card y no se reusan.
- Sin consentimiento `aggregate_anon`+, un cliente jamás aparece — ni
  “anonimizado a ojo” — en comparativas entre negocios.

### 6.3 Pseudonimización

- `domain_hash`/`handle_hash` = HMAC-SHA256 con clave local guardada fuera
  de la base y fuera de Git (variable de entorno / almacén de secretos).
  Un hash simple de un dominio es reversible por diccionario: no sirve.
- GOLD/exports nunca llevan `domain_display`, handles en claro, ni
  combinaciones raras que re-identifiquen (categoría + ciudad + fecha exacta
  de un único negocio = identificado aunque no lleve nombre).
- Agregados con k-anonimato práctico: no publicar celdas con <5 negocios.

### 6.4 Retención y borrado

- RAW: retención definida por cliente (sugerido: 24 meses o fin de relación
  + 90 días); SILVER igual; GOLD anonimizado según consentimiento.
- Borrado de un cliente = borrar su carpeta + su SQLite + regenerar GOLD sin
  él; debe ser una operación probada, no una promesa. Como cada cliente
  tiene su archivo, el borrado es verificable.
- Backups cifrados si salen del equipo; nunca adjuntar bases de clientes por
  email/WhatsApp.

---

## 7. Lineage (linaje) y reproducibilidad

### 7.1 Manifest por corrida (`manifest.json` junto al RAW)

```json
{
  "run_id": "01J…",
  "schema_version": "1.0.0",
  "tool": {"name": "openwebquality", "version": "0.1.0", "commit": "…"},
  "ruleset_version": "2026-12-23",
  "started_at_utc": "2026-12-23T19:48:00Z",
  "inputs": {"config_hash": "sha256:…", "urls_hash": "sha256:…",
             "declared_profiles": ["facebook", "instagram"]},
  "outputs": {"report_hash": "sha256:…", "coverage_pct": 57},
  "environment": {"python": "3.x", "platform": "…"},
  "consent_tier": "local_only",
  "supersedes": null
}
```

### 7.2 Reglas de linaje

- Cada artefacto derivado registra: de qué `run_id`/snapshot salió, con qué
  `transform_version` y código (commit), cuándo y con qué filtros.
- Nada se sobrescribe: correcciones = artefacto nuevo + enlace
  `supersedes`. El histórico de Konnect (72→74→78 crudo, con artefactos de
  espejo documentados) es exactamente el tipo de historia que el linaje
  debe preservar, no “limpiar”.
- Si una sonda externa falla o es bloqueada: `not_verifiable` con motivo,
  jamás convertido a `fail` en ninguna capa posterior.

### 7.3 Dataset card (obligatoria antes de cualquier GOLD)

Por cada snapshot: propósito y pregunta, fuentes y consentimientos incluidos,
rango de fechas, nº de sitios/corridas, definición de features y etiquetas,
ventanas temporales, exclusiones, riesgos de fuga (§8.3), limitaciones y
sesgos conocidos (p. ej. “solo negocios latinos de servicios en EE. UU. que
pidieron auditoría gratis”), y qué **no** debe usarse para afirmar.

---

## 8. Features y etiquetas futuras (hipótesis, no compromiso)

### 8.1 Features candidatas (desde reglas, explicables)

- Por dimensión: score y cobertura; conteos pass/fail/not_run por severidad.
- Presencia/consistencia: sameAs completo, triangulación config↔sitio↔schema,
  OG completo, llms.txt, schema local, hreflang recíproco, páginas huérfanas.
- Contexto grueso y consentido: tipo de negocio, idioma, nº de páginas,
  antigüedad del dominio si es pública y fiable.
- Deltas: cambio de hallazgos entre corridas (esto sí puede anticipar
  resultados; el nivel absoluto, mucho menos).

### 8.2 Etiquetas candidatas (externas, con autorización)

- Search Console: impresiones/clics 28/90 días después, por periodo cerrado.
- Comerciales: formularios/llamadas atribuibles en ventana definida.
- Operativas: hallazgo corregido en ≤30 días (predice adopción, no ventas).

Sin etiqueta externa no hay aprendizaje supervisado que valga: predecir el
propio score desde los propios hallazgos es circular.

### 8.3 Fugas (leakage) a prohibir por diseño

- Features calculadas con información posterior a la ventana de la etiqueta.
- Incluir el score total como feature para predecir resultados que el score
  ya resume sin aportar señal nueva (y luego venderlo como “IA”).
- Partir train/test por página o por corrida del mismo sitio: la unidad de
  partición es el **dominio**, y además corte temporal (entrenar con el
  pasado, evaluar en el futuro).
- Duplicados: mismo negocio con www/sin www, dominios espejo o re-auditorías
  contadas como sitios independientes.

---

## 9. Criterios para NO entrenar todavía (y cuándo reconsiderar)

### 9.1 Hoy se cumplen casi todas las señales de “no entrenar”

- [x] Menos de 500 dominios independientes con consentimiento aplicable
      (hoy: 1 laboratorio; beta prevista: 5–10).
- [x] Sin etiquetas externas sistemáticas (Search Console no conectado).
- [x] Cobertura de módulos incompleta/variable entre corridas.
- [x] Reglas y pesos aún cambiando (Social/Meta recién nacido, 2026-12-23).
- [x] Muestra sesgada: un solo negocio, un solo nicho, un solo idioma par.
- [x] Ninguna decisión de producto bloqueada esperando una predicción.
- [x] Sin línea base estadística simple contra la que comparar un modelo.

Mientras una sola de las tres primeras siga marcada, **no se entrena**, ni
“un modelito para probar” con datos de clientes: las pruebas se hacen con
datos sintéticos.

### 9.2 Puertas mínimas para reconsiderar ML clásico (no DL)

Todas, no algunas:

1. **Volumen y diversidad:** ≥500 dominios independientes con
   `ml_training`/`aggregate_anon`, varios tipos de negocio/ciudades/idiomas,
   y ≥3 corridas por sitio en una fracción sustancial.
2. **Etiquetas:** ventana cerrada y definición estable (p. ej. clics GSC a
   90 días) en ≥70% de los sitios, con faltantes analizados, no ignorados.
3. **Estabilidad:** `ruleset_version` estable ≥2 trimestres o mapeo
   explícito entre versiones; cobertura media ≥90%.
4. **Pregunta y línea base:** una decisión concreta (p. ej. ordenar el top-5
   de acciones) y una base heurística/regresión simple que el modelo deba
   superar en datos futuros, por dominio, con intervalo de confianza.
5. **Gobierno:** dataset card, revisión de privacidad/consentimientos,
   plan de monitoreo de deriva y de apagado si empeora las recomendaciones.

### 9.3 DL: puerta aún más alta

DL (redes, embeddings, fine-tuning) solo si ML clásico demuestra señal y el
cuello de botella es representación (texto/imagen a gran escala), con
órdenes de magnitud más datos etiquetados y presupuesto de cómputo/evaluación
aprobado. Para datos tabulares de auditoría, DL casi nunca es la herramienta:
árboles/regresión regularizada ganan en precisión, costo y explicabilidad —
y la explicabilidad es el producto que Konnect vende.

### 9.4 Lo que sí se hace mientras tanto

- Reglas + pesos transparentes, revisados con casos reales.
- Estadística descriptiva honesta: medianas por dimensión, antes/después,
  intervalos cuando N lo permita, y “N=1” dicho en voz alta cuando toque.
- Priorización por esfuerzo/impacto esperado cualitativo, etiquetada como
  criterio experto, no como predicción.

---

## 10. Plan de implementación por fases (cuando Luis lo autorice)

| Fase | Entrega | Tamaño | Criterio de aceptación |
|---|---|---|---|
| OWQ-01a | `manifest.json` + RAW inmutable por corrida (flag `--data-dir`) | S | Re-correr Konnect produce manifest con hashes y versiones |
| OWQ-01b | SQLite SILVER + migraciones + `--compare` desde base | M | Idempotencia probada; compare avisa si cambió el ruleset |
| OWQ-01c | Consentimiento/retención/borrado por cliente + docs ES/EN | S–M | Borrado de un cliente de prueba verificado de punta a punta |
| OWQ-01d | Export Parquet + consultas DuckDB de ejemplo (extra opcional) | S | Sin el extra, OWQ funciona igual; con él, agregados reproducibles |
| OWQ-01e | Ingesta GSC con autorización del dueño (fase 6 del roadmap) | L | Solo tokens del dueño, ventanas cerradas, sin promesas de ranking |
| — | GOLD/ML | — | Solo si §9.2 se cumple entero; decisión separada de Luis |

Cada fase: rama + PR + tests con fixtures sintéticos, probada primero en
konnectb.com, merge solo con aprobación de Luis. Sin release/PyPI por esta
vía sin autorización explícita, como ya está acordado.

---

## 11. Riesgos y antipatrones

- **Score circular:** entrenar para predecir el propio score y venderlo como
  predicción de clientes. Prohibido por §8.2.
- **Falso N:** contar páginas/corridas como si fueran negocios.
- **Deriva silenciosa:** cambiar una regla y comparar scores como si nada.
- **PII por la puerta de atrás:** evidencia, query strings, HTML guardado.
- **Base global de clientes** que nadie puede borrar ni entregar por partes.
- **Dependencia pesada obligatoria** (DuckDB/pyarrow) que rompe la
  instalación simple que hoy ya tiene cobertura incompleta.
- **Promesa comercial adelantada:** “IA que predice ventas” antes de tener
  etiquetas. El discurso sigue siendo readiness medible, no resultados
  garantizados.

## 12. Preguntas abiertas para Luis

1. ¿Retención por defecto de 24 meses para RAW/SILVER de clientes, o otra?
2. ¿El consentimiento `aggregate_anon` se pide al entregar el reporte gratis
   o solo a clientes pagados?
3. ¿Prioridad: OWQ-01a/b antes o después de la beta 5–10 negocios?
   (Recomendación: 01a antes de la beta, para que cada auditoría beta ya
   nazca con manifest y consentimiento; 01b puede esperar a ver demanda.)

---

*Documento de diseño OWQ-01. No se modificó código ni repositorios, no se
recolectaron datos nuevos y no se entrenó ningún modelo.*
