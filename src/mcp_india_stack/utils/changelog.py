"""Structured release changelog entries exposed via the ``india://changelog`` resource."""

from __future__ import annotations

from typing import Any

CHANGELOG_ENTRIES: list[dict[str, Any]] = [
    {
        "version": "0.8.1",
        "date": "2026-12-07",
        "changes": [
            "Aadhaar XML-DSig digest/C14N enforcement (#30, #31)",
            "Dependency CVE remediation, key rotation, and SSRF/server hardening",
            "e-Invoice fiscal year hyphen fix (#29)",
        ],
    },
    {
        "version": "0.8.0",
        "date": "2026-11-05",
        "changes": [
            "Authenticity System (PRs 8a-8d)",
            "A0-A4 multi-tier attestation envelope on all verifying tools",
            "Signed dataset manifests and Ed25519 supply chain verification",
            "A3 cryptographic signed artifact verification for e-invoice and Aadhaar",
            "A4 opt-in provider interface with circuit breaker, rate limiting, and SSRF defense",
        ],
    },
    {
        "version": "0.7.1",
        "date": "2026-11-04",
        "changes": [
            "Close architectural and hardening gaps G1-G13",
            "Offline-first network classification and guarantees (G1)",
            "Hardened CDN dataset refresh pipeline (G2)",
            "Tool registry and catalog reconciliation (G3)",
            "Legal notice and relative link validation (G4)",
            "Repository root hygiene and documentation migration (G5)",
            "Tax rules audit, provenance metadata, and automated staleness monitoring (G6)",
            "Legal dataset provenance and court fee/stamp duty validation (G7)",
            "Aadhaar PII masking and redaction logging filter (G8)",
            "Bulk request bounds and isolated executor (G9)",
            "SSE transport docs, /health probe, and rate limiting (G10)",
            "Experimental yfinance market data hardening (G11)",
            "Least-privilege CI workflow governance (G12)",
            "Dataset provenance documentation and inventory coverage (G13)",
        ],
    },
    {
        "version": "0.7.0",
        "date": "2026-10-29",
        "changes": [
            "Offline-only bundled datasets; removed runtime CDN downloads and caching",
            "Hardened CI security gates (Bandit, pip-audit, lock drift, smoke test)",
            "Added 20 architectural regression guards (G01-G20)",
            "Extracted 9 inline tools to tools/ package and achieved 100% core parity",
        ],
    },
    {
        "version": "0.6.9",
        "date": "2026-10-02",
        "changes": [
            "Update 6/7: Dependency reproducibility",
            "Added requirements.txt lockfile for deterministic CI builds",
            "Pinned upper bounds for behavior-sensitive dependencies (polars, yfinance)",
            "Isolated yfinance behind a clean provider abstraction",
        ],
    },
    {
        "version": "0.6.7",
        "date": "2026-10-02",
        "changes": [
            "Update 5/7: Decomposed server.py by domain",
            "Extracted 7 registration modules (kyc, tax, banking, finance, etc)",
            "Extracted inline tools (esic_code, epf_code, digilocker, etc) to tools dir",
        ],
    },
    {
        "version": "0.6.6",
        "date": "2026-10-02",
        "changes": [
            "Update 4/7: Centralized normalization pipeline",
            "Routed UPI and pincode through shared normalizer",
            "Hoisted local normalization imports to module level",
        ],
    },
    {
        "version": "0.6.5",
        "date": "2026-09-21",
        "changes": [
            "Update 3/7: Resolved dead/unsafe scaffolding",
            "Removed insecure raw-SQL execution from database.py",
            "Redesigned telemetry with HMAC-SHA256 pseudonymization",
            "Implemented Permission Tier classification for all 78 tools",
        ],
    },
    {
        "version": "0.3.0",
        "date": "2026-04-28",
        "changes": [
            "Added ToolAnnotations to all tools",
            "Added PermissionTier enum",
            "Added opt-in live GSTN/IFSC lookup",
            "Added bulk_validate_gstin",
            "Added HRA, Capital Gains, Advance Tax calculators",
            "Added BBPS biller directory",
            "Added structured telemetry",
            "Added input normalization layer",
            "Added confidence scoring",
            "Added server status resource",
        ],
    },
    {
        "version": "0.2.0",
        "date": "2024-12",
        "changes": [
            "Initial release with 17 tools",
        ],
    },
]
