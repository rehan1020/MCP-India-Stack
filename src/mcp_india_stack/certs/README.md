# Trust Anchor Certificates Directory

Place official government public X.509 certificates (`.pem`) here for default offline **A3** verification:

- `uidai/uidai_offline_public.pem`: Official UIDAI Paperless Offline e-KYC public certificate
- `einvoice/nic_einvoice_public.pem`: Official NIC / GSTN e-Invoice QR verification public certificate

> Placeholder synthetic test certificates were intentionally removed because their private keys were previously committed in test fixtures. Pass official public certificates via `cert_path` or place them here before using A3 verification in production.
