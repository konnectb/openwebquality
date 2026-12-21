# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes (local MVP) |

## Reporting a vulnerability

Do not open a public issue for a vulnerability or for anything that could expose a third-party site or user.

Use GitHub private vulnerability reporting: **Security → Report a vulnerability**. Include:

- affected version and component,
- a minimal reproduction (local fixture preferred),
- impact and any suggested fix.

Do not test the vulnerability against sites you do not own or have written permission to test.

## Scope

In scope:

- SSRF or URL validation bypasses (redirects, DNS, schemes, ports, encoded addresses),
- path traversal or arbitrary file write through report output,
- XSS or HTML injection in generated reports,
- denial-of-service through unbounded crawl, response size, redirects or tool execution,
- credential or secret exposure in logs, reports or artifacts.

Out of scope for this project:

- Findings produced by auditing a third-party site (these are product output, not vulnerabilities in OpenWebQuality),
- Vulnerabilities in Lighthouse, Playwright, Chromium, axe-core or Python dependencies that are already fixed upstream,
- Basic Security module findings (headers, cookies, TLS configuration) reported on customer sites.

## Security controls in this MVP

- Public `http`/`https` targets only by default; credentials in URLs rejected; ports restricted to 80/443.
- DNS resolution checks reject private, loopback, link-local, reserved, multicast and unspecified addresses.
- Redirects are followed manually with validation on every hop and a limit of 5.
- Bounded response size, bounded crawl depth (max 25 pages), bounded link checks, per-target delay.
- Read-only `GET` requests; no authentication or intrusive checks.
- Optional browser helpers use a Playwright route guard and validate the final URL in Python.
- Report HTML escapes all dynamic content and restricts reference links to `http://` and `https://`.
- `--allow-private` is only for local tests and fixtures and must not be used with untrusted URLs.

## Known limitations

- DNS rebinding between validation and connection is not fully eliminated in v0.1.0. Run untrusted audits behind an egress policy.
- There is no sandbox for Node helpers beyond Chromium's normal process model and the route guard.
- The security module is a configuration review, not a penetration test.
