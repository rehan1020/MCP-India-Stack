# Trust Anchors & Digital Certificate Registry

This document describes the trust-anchor model used by `mcp-india-stack` for **A3** signed-artifact verification (`verify_einvoice_qr` and `verify_aadhaar_offline_artifact`).

---

## 1. Official Trust Anchors (Production Requirement)

For offline verification against authentic government-issued artifacts, obtain the official X.509 public certificates directly from the issuing authorities and either supply them via the `cert_path` parameter or deploy them at the default certificate paths:

| Default Certificate Path | Authority / Purpose | Algorithm | Primary Source URL |
| :--- | :--- | :--- | :--- |
| `src/mcp_india_stack/certs/einvoice/nic_einvoice_public.pem` | National Informatics Centre (NIC) / GSTN e-Invoice QR verification | RSA-2048 | [NIC e-Invoice Portal](https://einvoice1.gst.gov.in/) |
| `src/mcp_india_stack/certs/uidai/uidai_offline_public.pem` | Unique Identification Authority of India (UIDAI) Paperless Offline e-KYC | RSA-2048 | [UIDAI Resident Portal](https://uidai.gov.in/) |

> [!IMPORTANT]
> **Security Notice (Key Hygiene)**: Previous versions shipped synthetic test certificates whose private keys were stored in `tests/fixtures/certs/`. Those placeholder certificates (`0F695E4612F3AABB894DD26F8FA455216D4E47F37036030D967D8186D9C7E5AE` and `FF2078FDDA99C30531AC4F52FF27C966AC0949BDDDE4F57338672692224A0137`) have been permanently removed from default trust so forged artifacts can never verify as Level A3 by default. Test suites generate ephemeral keypairs dynamically in memory. When no official certificate is provisioned at the default path and no `cert_path` is supplied, verification fails closed (`valid: false`, `level: null`).

---

## 2. Certificate Lifecycle & Rotation Policy

1. **Expiry Enforcement**:
   - Every verification operation inspects the X.509 `not_valid_before` and `not_valid_after` timestamps against the current UTC clock.
   - When a supplied certificate has expired or is not yet valid, the tool fails closed with an explicit `certificate_expired` or `certificate_not_yet_valid` check failure.
2. **Key Rotation**:
   - New certificates issued by NIC or UIDAI are placed in the corresponding directory under `src/mcp_india_stack/certs/` (or supplied explicitly via `cert_path`).
   - Do not commit private keys into test fixtures or package assets.
3. **Offline Trust Model**:
   - When certificates are deployed locally inside the environment or passed via `cert_path`, no CRL or OCSP calls are made across the network, preserving strict zero-auth offline operation.
