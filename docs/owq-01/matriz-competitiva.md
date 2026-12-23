# OWQ-01 — Matriz competitiva de OpenWebQuality

Fecha: 2026-12-23. Investigación documental, **no publicada**. Precios en USD salvo indicación, verificados en fuentes secundarias que citan páginas oficiales de cada vendor en nov–dic 2026; confirmar antes de presupuestar. Contexto OWQ: herramienta abierta, $0, laboratorio konnectb.com (~89/100 equivalente en vivo 2026-12-23), 7 dimensiones tras módulo Social/Meta + fix hreflang; mide *readiness*, no rankings ni ventas.

## Resumen ejecutivo

- **Nadie ocupa el cruce completo** que busca OWQ: auditoría técnica + entidad/sameAs + cómo se comparte en Facebook/Instagram/WhatsApp + Google local + preparación GEO/AEO, en un solo reporte ES/EN para negocio pequeño, gratis, sin cuenta y sin scraping.
- Los gigantes SEO (Semrush/Ahrefs) ganan en datos propietarios imposibles de replicar a $0: backlinks, keywords, rank tracking, tráfico estimado y ahora visibilidad IA por prompts. OWQ **no debe competir ahí**.
- Los especialistas gratuitos (Lighthouse/PSI, axe, Observatory, ZAP, WebPageTest) ganan en profundidad de su nicho. OWQ debe **orquestar/integrar** esos motores abiertos o sus APIs gratuitas, no reimplementarlos peor.
- Screaming Frog es el crawler técnico de referencia a bajo costo ($279/año, gratis hasta 500 URLs), pero es desktop, en inglés, orientado a SEO técnico, sin entidad social ni reporte cliente.
- GEO/AEO (Profound/Peec/Otterly) mide menciones/citaciones en respuestas IA cobrando por prompt ($29–$495/mes, enterprise custom). OWQ puede medir gratis la **preparación citable** (robots IA, llms.txt, schema, entidad, contenido extraíble), nunca prometer citación.
- Diferenciación $0 defendible: **honestidad verificable** ("no verificable" ≠ "mal"), triangulación de entidad, reporte accionable ES/EN, crawling legal declarado, y caso de éxito Konnect antes/después.

## Matriz por capacidad

Leyenda: ● fuerte/nativo · ◐ parcial, add-on, pago o una página · ○ no / no es su trabajo

| Capacidad | OWQ (meta) | Lighthouse | PSI | Semrush | Ahrefs | Screaming Frog | WebPageTest | axe | ZAP | Mozilla Observatory | GEO/AEO* |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Crawl multi-página del sitio | ● sitemap+grafo | ○ 1 página | ○ 1 URL | ● | ● | ● | ○ 1 test | ○ 1 página | ◐ spider seguridad | ○ 1 host | ○ |
| SEO técnico (titles, canonical, hreflang, duplicados, enlaces rotos) | ● | ◐ básico 1 pág. | ◐ vía Lighthouse | ● | ● 170–180+ checks | ● 300+ issues | ○ | ○ | ○ | ○ | ◐ citabilidad (Otterly) |
| Performance lab (LCP/CLS/TBT) | ◐ integrar Lighthouse | ● | ● | ◐ | ◐ vía PSI | ◐ vía PSI API pago | ● waterfall/filmstrip | ○ | ○ | ○ | ○ |
| Datos de campo reales (CrUX INP/LCP/CLS 28 días) | ◐ vía PSI API gratis | ○ | ● | ○ | ◐ GSC/PSI | ◐ integraciones pago | ○ lab real, no campo | ○ | ○ | ○ | ○ |
| Accesibilidad WCAG automatizada | ◐ integrar axe-core | ◐ subconjunto axe | ◐ | ◐ | ◐ | ○ | ○ | ● estándar, cero falsos positivos como meta | ○ | ○ | ○ |
| Seguridad: headers/CSP/HSTS/TLS | ● básico | ◐ best practices | ◐ | ○ | ○ | ○ | ◐ | ○ | ◐ pasivo | ● especialista | ○ |
| Seguridad: escaneo activo vulnerabilidades | ○ fuera de alcance | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● spider+activo | ○ | ○ |
| Backlinks / keywords / rank / tráfico estimado | ○ no replicable $0 | ○ | ○ | ● | ● | ◐ APIs de terceros pago | ○ | ○ | ○ | ○ | ○ |
| Entidad / sameAs / consistencia web↔social | ● diferenciador | ○ | ○ | ◐ local toolkit aparte | ○ | ○ | ○ | ○ | ○ | ○ | ◐ marca en IA |
| Social/Meta: OG/Twitter, preview FB/WhatsApp, handles | ● diferenciador | ○ | ○ | ◐ toolkit social aparte | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| Google local / GBP / NAP / área de servicio | ● schema+enlace, sin inventar | ○ | ○ | ◐ Local toolkit pago | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| GEO/AEO readiness (robots IA, llms.txt, schema, extraíble) | ● gratis | ◐ Agentic Browsing experimental 13.3+ | ◐ | ◐ audit AI-ready en planes altos | ◐ AI discoverability | ◐ config IA pago | ○ | ○ | ○ | ○ | ◐ auditoría citable |
| GEO/AEO visibilidad real (prompts, menciones, share of voice) | ○ no prometer | ○ | ○ | ◐ planes AI Search | ◐ prompts/add-on Brand Radar | ○ | ○ | ○ | ○ | ○ | ● su núcleo, pago/prompt |
| Reporte cliente no técnico ES/EN + top acciones | ● diferenciador | ○ técnico EN | ○ técnico | ◐ dashboards EN, agencia | ◐ EN | ○ tablas EN | ○ técnico | ○ dev EN | ○ seguridad EN | ○ técnico EN | ◐ marketing EN |
| Antes/después comparable | ● `--compare` | ◐ CI/manual | ○ | ● histórico pago | ● histórico pago | ◐ comparar crawls pago | ◐ historial pago | ◐ plataforma paga | ◐ | ○ | ● tendencias pago |
| CI / API / automatización | ● CLI/Action meta | ● CI/Node | ● API gratis | ● API pago | ● API pago | ◐ CLI/headless pago, MCP | ◐ API pago | ● axe-core/CI | ● automatización | ◐ API gratis | ◐ integraciones pago |
| Sin cuenta, local, open source | ● | ● Apache-2.0 | ◐ web Google | ○ SaaS | ○ SaaS | ◐ desktop propietario | ◐ source-available, SaaS | ● axe-core MPL-2.0 | ● Apache-2.0 | ● gratis web | ○ SaaS |
| Precio entrada útil | **$0** | $0 | $0 | $139.95/mes SEO; free 10 reportes/día | $29 Starter limitado; $129 Lite; free solo sitio verificado | $0 hasta 500 URLs; $279/usuario/año | $0 limitado; API/historial pago | $0 extensión/core; DevTools pago | $0 | $0 | €29/mes Otterly Lite; $95 Peec; Profound enterprise custom |

\* GEO/AEO = Profound, Peec AI, Otterly.AI como referencia; Semrush/Ahrefs también venden tracking IA.

## Ficha por competidor

### Google Lighthouse
Motor abierto de auditoría de **una página**: Performance, Accessibility, Best Practices, SEO (0–100) y desde 13.3 categoría experimental Agentic Browsing (árbol de accesibilidad, WebMCP, llms.txt). Corre en DevTools, CLI, Node y CI; puede auditar staging/logueado. Performance = FCP 10%, Speed Index 10%, LCP 25%, TBT 30%, CLS 25%. SEO es checklist básico, no auditoría de sitio; accesibilidad es subconjunto basado en axe. **Gap que deja:** sitio completo, entidad, social, local, cliente ES. **OWQ:** integrarlo/empaquetarlo; no competir en scoring de performance.

### PageSpeed Insights (PSI)
Lighthouse en servidores Google + **campo CrUX** 28 días (LCP, INP, CLS, FCP, TTFB) móvil/desktop, sin cuenta, con API gratuita. Es la referencia para Core Web Vitals reales. **Gap:** una URL, sin crawl, sin entidad/social, reporte técnico. **OWQ:** consumir PSI API opcional con estado honesto si no hay datos CrUX (sitios pequeños suelen no tenerlos: decir "sin datos de campo", no inventar).

### Semrush
Suite marketing amplia: SEO, contenido, local, social, ads, PR en toolkits separados; planes SEO+AI Search añaden tracking de prompts y sentimiento de marca IA. Site Audit amplio; rendering JS recién en Pro+ ($299/mes); audit AI-ready (acceso de crawlers IA) en planes Starter+ ($199/mes). Entrada útil $139.95/mes ($117.33 anual); free = 1 proyecto demo, 10 reportes/día. **Gap:** precio, complejidad, inglés, datos ≠ arreglo para negocio latino pequeño; social/local son extras pagos desconectados de la auditoría web. **OWQ:** no replicar base de datos; ganar en foco, idioma y precio.

### Ahrefs
Suite SEO centrada en Site Explorer (backlinks/tráfico), Keywords, Site Audit (170–180+ issues, JS rendering), Rank Tracker, Content Explorer. Free útil **solo para sitios verificados propios** (5.000 créditos crawl/mes/proyecto); Starter $29/mes muy limitado en créditos; Lite $129/mes plan de trabajo real. IA: prompts incluidos limitados + Brand Radar add-on desde ~$199/mes. **Gap:** competidores/backlinks tras pago, sin entidad social/WhatsApp, sin reporte cliente ES. **OWQ:** auditoría de cualquier sitio público declarado, sin verificación ni créditos, a cambio de no tener índice de enlaces.

### Screaming Frog SEO Spider
Crawler desktop Win/Mac/Linux, referencia técnica: 300+ issues, duplicados, hreflang, canonicals, sitemap, visualizaciones. Free real hasta **500 URLs** sin registro; licencia $279/usuario/año desbloquea ilimitado (límite RAM), JS rendering, extracción custom XPath/CSS/regex, guardado/comparación, scheduling, GA/GSC/PSI y APIs IA/MCP. **Gap:** sin base keywords/backlinks propia, sin social/entidad/local, salida en tablas para SEOs, no SaaS ni reporte cliente. **OWQ:** igualar lo esencial para sitios pequeños (sitemap, grafo, duplicados, huérfanas) gratis y abierto; no perseguir extracción custom ni millones de URLs.

### WebPageTest
Performance lab profunda desde ubicaciones/dispositivos/conexiones reales: waterfall, filmstrip/video, múltiples corridas, terceros render-blocking. Gratis limitado (cuenta free ~150 tests/mes e historial 60 días según fuente 2026; API/bulk/historial en pago). **Gap:** solo performance, una página/test, técnico. **OWQ:** citarlo como profundización manual; no construir waterfall propio a $0.

### axe (Deque)
Estándar de accesibilidad automatizada: axe-core abierto (MPL-2.0) + extensión DevTools gratis con escaneos ilimitados; planes pagos añaden guided testing y reglas avanzadas. Filosofía cero falsos positivos: si marca, es problema real; silencio ≠ conformidad WCAG (hace falta test manual). Es también la base de la categoría Accessibility de Lighthouse. **Gap:** solo a11y, una página/vista. **OWQ:** integrar axe-core por página clave y declarar cobertura parcial con honestidad.

### ZAP (ex OWASP ZAP)
Escáner de seguridad web abierto Apache-2.0: spider, escaneo pasivo y **activo** (ataca páginas descubiertas), automatizable. Salió de OWASP en 2023, marca ZAP by Checkmarx desde 2024, sigue open source. **Gap/riesgo:** requiere conocimiento de seguridad y autorización explícita del dueño; escaneo activo contra terceros es inaceptable para el modelo Konnect. **OWQ:** quedarse en headers/TLS/configuración pasiva; recomendar ZAP solo con permiso escrito, nunca como feature por defecto.

### Mozilla Observatory (MDN)
Auditoría gratuita sin cuenta de headers HTTP/TLS/CSP/HSTS, más estricta que Security Headers; API gratuita con rate limit. **Gap:** solo superficie de seguridad de un host. **OWQ:** cubrir ese checklist en la dimensión Seguridad y enlazar Observatory como verificación externa independiente.

### GEO/AEO: Profound, Peec AI, Otterly.AI (+ Semrush/Ahrefs IA)
Miden si ChatGPT/Perplexity/Gemini/AI Mode mencionan/citan/recomiendan la marca ante un set de prompts, con share of voice, fuentes y tendencias diarias. Precios dic 2026: Otterly Lite €29/mes (16 prompts, 4 motores), Standard €189 (120); Peec Starter $95/mes (50 prompts, 3 modelos, usuarios ilimitados), Pro $245 (150), Advanced $495 (350); Profound retiró planes self-serve y quedó enterprise custom. Costo ~€1,2–1,9 por prompt/mes. Otterly añade auditoría GEO de citabilidad; Profound añade agentes de contenido/atribución. Advertencia metodológica: respuestas IA inestables; con pocos prompts la variación es alta (se estabiliza ~50+ prompts). **Gap:** caro para negocio pequeño, mide resultado sin arreglar la base técnica/entidad, en inglés, sin social/local. **OWQ:** readiness citable gratis + educación honesta; tracking de prompts solo vía cuentas/APIs del dueño en fase tardía, sin promesas.

## Gaps del mercado (oportunidad OWQ)

1. **Entidad fragmentada:** nadie triangula gratis web ↔ schema sameAs ↔ enlaces visibles ↔ perfiles declarados (FB/IG/TikTok/YouTube/GBP/WhatsApp) y reporta diferencias con evidencia.
2. **Compartibilidad social:** OG/Twitter/preview WhatsApp-Facebook casi no se califica en auditorías SEO clásicas; para negocios que venden por WhatsApp es el momento de la verdad.
3. **Negocio local latino en EE. UU.:** reporte ES/EN simple ("qué te cuesta llamadas", top 5 acciones, esfuerzo, quién lo hace) no existe a $0; Semrush/Ahrefs/Frog hablan a SEOs en inglés.
4. **GEO readiness sin humo:** entre el checklist técnico y el tracking pago por prompt falta la capa gratuita: ¿pueden los crawlers IA entrar?, ¿la entidad es inequívoca?, ¿el contenido es extraíble/citable?, ¿llms.txt coherente?
5. **Honestidad de cobertura:** scores con módulos NOT_RUN o datos CrUX ausentes se presentan como verdades; OWQ puede diferenciarse mostrando cobertura, evidencia y "no verificable" en grande.
6. **Legalidad como feature:** crawling declarado, robots respetado, sin scraping de perfiles ni escaneo activo; frente a herramientas que raspan o atacan, es argumento comercial y de cumplimiento Meta/Google.
7. **Antes/después vendible:** comparativa fechada gratuita para probar mejora (caso Konnect) sin histórico SaaS pago.

## Diferenciación $0: qué construir / qué no

**Construir (barato, parseo + motores abiertos):**
- Triangulación de entidad/sameAs + validadores de handles/URLs sociales, wa.me y GBP.
- Preview de compartido FB/WhatsApp desde OG, con peso/dimensiones de imagen.
- Crawler multi-página educado por sitemap: duplicados, huérfanas, profundidad, hreflang recíproco, enlaces rotos, grafo interno.
- GEO readiness: reglas robots para GPTBot/ClaudeBot/PerplexityBot/Google-Extended declaradas, llms.txt vs sitemap, schema completo, extractabilidad (encabezados, FAQ real visible, datos NAP).
- Integraciones opcionales gratuitas con fallback honesto: PSI API (campo+lab), axe-core, checklist Observatory; Lighthouse empaquetado para que Performance/a11y no queden NOT_RUN.
- Reporte cliente ES/EN, top 5 acciones, `--compare`, HTML compartible; CLI/GitHub Action/PyPI para adopción.

**No construir (imposible o riesgoso a $0):**
- Índice de backlinks, volumen de keywords, rank tracking, tráfico estimado (Semrush/Ahrefs).
- Tracking diario de prompts IA multi-motor (costo por prompt, inestabilidad, términos de plataformas).
- Escaneo activo de vulnerabilidades tipo ZAP por defecto; scraping de FB/IG/TikTok; reseñas/rankings raspados.
- Waterfall/filmstrip propio tipo WebPageTest; rendering JS masivo tipo Frog pago más allá de páginas clave.

**Posicionamiento en una frase:** "La auditoría abierta y gratuita que califica si un negocio puede ser encontrado, entendido y compartido — Google, redes, WhatsApp e IA — con evidencia y sin promesas de rankings." Konnect cobra por corregir/conectar/medir; OWQ abierto genera confianza, adopción y leads.

**Riesgos competitivos:** Lighthouse Agentic Browsing puede absorber GEO readiness básico; Semrush/Ahrefs ya bajan IA a planes medios; Frog añade IA/MCP. Defensa: velocidad en entidad/social/ES-EN y comunidad beta real, no amplitud de features.

## Fuentes

- Lighthouse/PSI: https://axonbuild.com/blog/lighthouse-audit/ · https://pittsburghseoservices.com/downloads/google-lighthouse/ · https://seorocket.ai/blog/google-lighthouse/
- Semrush vs Ahrefs precios/features dic 2026: https://themarketopia.com/compare/semrush-vs-ahrefs · https://reprospot.com/ahrefs-vs-semrush/ · https://dr-checker.com/blog/ahrefs-vs-semrush · https://www.aiocopilot.com/blog/best-seo-audit-tools-comparison-2026
- Screaming Frog: https://shila.so/blog/screaming-frog · https://gtmfolio.com/software/screaming-frog · https://saaspare.com/tools/screaming-frog
- WebPageTest/axe/ZAP/Observatory: https://www.testmuai.com/blog/website-testing-tools/ · https://adamgreenough.net/blog/free-online-testing-tools-for-your-website/ · https://utsavkalathiya-freelance.vercel.app/blog/free-developer-tools-2026
- GEO/AEO Profound/Peec/Otterly: https://bestaifor.me/blog/profound-vs-peec-ai-vs-otterly-ai-visibility-tracker-2026 · https://aeoindex.co/ai-visibility-tools · https://www.bluenoseanalytics.com/blog/best-answer-engine-optimization-aeo-tools/
- Contexto interno OWQ/Konnect: `workspace/konnect-caso-exito/openwebquality-super-herramienta-roadmap.md`, `workspace/konnect-caso-exito/openwebquality-experimento-konnect.md`
