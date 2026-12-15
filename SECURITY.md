# 🔐 Security Policy  
Cloudflare Network Diagnostic Tool • MCP Servers • Installers • Documentation

This document defines the security expectations, reporting process, and hardening guidelines
for this repository.  
The goal is to ensure safe execution of diagnostics, secure MCP server behavior, and
protection of user systems.

---

## 📣 Reporting a Vulnerability

If you discover a security issue, **DO NOT** open a public GitHub Issue.

Instead, please report it privately using [GitHub's private vulnerability reporting](https://github.com/hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0/security/advisories/new).

Please include:

- A clear description of the issue  
- Steps to reproduce  
- Impact assessment  
- Proof‑of‑concept (if applicable)  
- Suggested remediation (optional)

You will receive an acknowledgment within **48 hours** and a full response within **7 days**.

---

## 🧩 Supported Components

Security coverage applies to:

- **Python MCP Server** (`server/index.py`)
- **Node MCP Server** (`server/index.js`)
- **Installer Pack** (shell, PowerShell, Python, Node CLI)
- **Templates, Docs, and Tools**

---

## 🛠️ MCP Server Security Model

The MCP server is designed with a **restricted execution model**:

### ✔ Limited Execution Surface  
- Network access happens only through the tools below: DNS resolution, the
  caller-supplied DoH URL, a TCP connect to `1.1.1.1:443`, and the system trace utility  
- No arbitrary file system writes  
- No privileged system calls  
- No remote code execution pathways (no shell, no `eval`, no dynamic imports)  

### ✔ Tools Are Explicitly Whitelisted  
Only the tools implemented in `server/index.py` and `server/index.js` are exposed:

- `dns_check` — resolves IPv4/IPv6 addresses for a caller-supplied domain  
- `doh_test` — sends a request to a caller-supplied HTTP(S) DNS-over-HTTPS URL  
- `trace_route` — runs the system `traceroute`, `tracepath` or `tracert` for a host or IP  
- `health_score` — TCP connectivity check against `1.1.1.1:443`  
- `export_results` — formats a caller-supplied result object as JSON or CSV  

Every tool validates its arguments (types, required keys, no whitespace in
destinations, no credentials in URLs). Every network or process operation is
bounded: DoH 5 s, trace 20 s, TCP probe 3 s, and DNS runs through the system
resolver's own timeouts.

The address check applies to `doh_test`. `dns_check` and `trace_route` resolve or
trace the host the caller names without an address filter, because that is the
diagnostic they perform and neither fetches a body from the target. The test
switch `CNDT_DOH_TEST_ORIGIN` excuses only a loopback peer, so it cannot be
pointed at a private host.

### ✔ No Resource or Prompt Access  
The servers expose tools only. No MCP resources, prompts, or file templates are
served, and `trace_route` invokes its utility with an argv array rather than a
shell.

### ✔ No User Data Retention  
The MCP server does **not** store:

- personal data  
- diagnostic history  
- IP addresses  
- logs outside the local session  

---

## 🧰 Installer Security

All installers (shell, PowerShell, Python, Node CLI):

- Perform **local installation only**  
- Do **not** elevate privileges  
- Do **not** modify system files  
- Verify required dependencies (Python 3, Node.js)  
- Register MCP configs in user‑scoped directories only  

### Integrity Verification  
Each release includes:

- `mcp-installer-pack.tar.gz`
- `SHA256SUMS`

Users should verify:

```bash
sha256sum -c SHA256SUMS
```

## Test Fixtures

`Tools/doh-tls-reset-key.pem` is a **private key that protects nothing**. With
`Tools/doh-tls-reset-cert.pem` it forms a self-signed loopback certificate (`CN` and SAN
`IP:127.0.0.1`, valid to 2126) that `Tools/check-conformance.py` serves from a throwaway
`127.0.0.1` listener to prove both servers report a reset inside a TLS body the same way.
Each server is told to trust that one certificate for that one session, through
`SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS`; nothing installs it, and no server, installer or
release artifact reads it. A secret scanner that reports the key has found a fixture, not a
leak: `.github/secret_scanning.yml` excludes the file from GitHub secret scanning for that
reason. It is committed, not generated, so the check needs no `openssl` on a runner that
lacks one.
