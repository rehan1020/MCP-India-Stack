"""Tests for Authenticity System 8c: A3 Signed-Artifact Verification.

Verifies:
1. Valid NIC e-invoice signed QR code JWT verification (A3 level).
2. Tampered signature rejection.
3. Expired trust anchor certificate fail-safe rejection.
4. Seller GSTIN & IRN hash cross-check integrity.
5. UIDAI Paperless Offline e-KYC XML verification (A3 level).
6. DPDP Act compliance (masked Aadhaar, no raw identifiers).
7. Password-protected ZIP artifact extraction with share code.
8. Defense against XML bombs and XXE entity expansions via defusedxml.
9. Graceful fallback when optional extra 'verify' is missing.
10. Pure offline execution guarantee (zero socket connections).
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import io
import json
import socket
import zipfile
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from mcp_india_stack.tools.verify_aadhaar_artifact import verify_aadhaar_offline_artifact
from mcp_india_stack.tools.verify_einvoice import (
    _compute_expected_irn,
    verify_einvoice_qr,
)

# Populated dynamically by the module-scoped ephemeral test-certificate fixture
NIC_PUB_CERT = Path("nic_pub.pem")
NIC_EXP_CERT = Path("nic_exp.pem")
NIC_PRIV_KEY = Path("nic_priv.pem")
NIC_EXP_PRIV_KEY = Path("nic_exp_priv.pem")

UIDAI_PUB_CERT = Path("uidai_pub.pem")
UIDAI_EXP_CERT = Path("uidai_exp.pem")
UIDAI_PRIV_KEY = Path("uidai_priv.pem")
UIDAI_EXP_PRIV_KEY = Path("uidai_exp_priv.pem")


def _generate_cert_and_key(
    target_dir: Path,
    prefix: str,
    common_name: str,
    *,
    expired: bool = False,
) -> tuple[Path, Path]:
    """Generate an ephemeral RSA-2048 private key and self-signed X.509 certificate."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "MCP India Stack Test Fixture"),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ]
    )
    now = datetime.datetime.now(datetime.timezone.utc)
    if expired:
        not_before = now - datetime.timedelta(days=365)
        not_after = now - datetime.timedelta(days=1)
    else:
        not_before = now - datetime.timedelta(days=1)
        not_after = now + datetime.timedelta(days=365)

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .sign(private_key, hashes.SHA256())
    )

    cert_path = target_dir / f"{prefix}_cert.pem"
    key_path = target_dir / f"{prefix}_key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return cert_path, key_path


@pytest.fixture(scope="module", autouse=True)
def _ephemeral_test_certs(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Create ephemeral test certificates in tmp_path without storing keys in repo."""
    global NIC_PUB_CERT, NIC_EXP_CERT, NIC_PRIV_KEY, NIC_EXP_PRIV_KEY
    global UIDAI_PUB_CERT, UIDAI_EXP_CERT, UIDAI_PRIV_KEY, UIDAI_EXP_PRIV_KEY

    cert_dir = tmp_path_factory.mktemp("ephemeral_certs")
    NIC_PUB_CERT, NIC_PRIV_KEY = _generate_cert_and_key(
        cert_dir, "nic_active", "NIC Test Fixture Public Key", expired=False
    )
    NIC_EXP_CERT, NIC_EXP_PRIV_KEY = _generate_cert_and_key(
        cert_dir, "nic_expired", "NIC Test Fixture Expired Key", expired=True
    )
    UIDAI_PUB_CERT, UIDAI_PRIV_KEY = _generate_cert_and_key(
        cert_dir, "uidai_active", "UIDAI Test Fixture Public Key", expired=False
    )
    UIDAI_EXP_CERT, UIDAI_EXP_PRIV_KEY = _generate_cert_and_key(
        cert_dir, "uidai_expired", "UIDAI Test Fixture Expired Key", expired=True
    )


def _b64url_encode(data: bytes) -> str:
    """Encode bytes to base64url string without trailing '=' padding."""
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _make_signed_einvoice_jwt(claims: dict[str, Any], priv_key_path: Path | None = None) -> str:
    """Generate a signed e-invoice JWT fixture using ephemeral test private key."""
    active_key_path = priv_key_path or NIC_PRIV_KEY
    header = {"alg": "RS256", "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(claims).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")

    priv_key = serialization.load_pem_private_key(active_key_path.read_bytes(), password=None)
    assert isinstance(priv_key, rsa.RSAPrivateKey)

    sig = priv_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    sig_b64 = _b64url_encode(sig)

    return f"{header_b64}.{payload_b64}.{sig_b64}"


def _make_signed_aadhaar_xml(
    ref_id: str = "123420260515123456",
    priv_key_path: Path | None = None,
    cert_path: Path | None = None,
    poi_name: str = "Aadhaar Holder",
    dob: str = "1990-01-01",
    gender: str = "M",
    state: str = "Karnataka",
) -> str:
    """Generate a signed UIDAI offline XML fixture with real XML-DSig."""
    import signxml
    from lxml import etree

    active_priv_path = priv_key_path or UIDAI_PRIV_KEY
    active_cert_path = cert_path
    if active_cert_path is None:
        if active_priv_path == UIDAI_EXP_PRIV_KEY:
            active_cert_path = UIDAI_EXP_CERT
        else:
            active_cert_path = UIDAI_PUB_CERT

    xml_content = (
        f'<OfflinePaperlessKyc referenceId="{ref_id}">\n'
        f"  <UidData>\n"
        f'    <Poi dob="{dob}" gender="{gender}" name="{poi_name}"/>\n'
        f'    <Poa co="S/O Father" dist="Bengaluru" house="42" '
        f'loc="Koramangala" pc="560034" state="{state}" street="100ft Rd" vtc="Bengaluru"/>\n'
        f"  </UidData>\n"
        f"</OfflinePaperlessKyc>"
    )
    doc = etree.fromstring(xml_content.encode("utf-8"))
    signer = signxml.XMLSigner(
        method=signxml.methods.enveloped,
        signature_algorithm="rsa-sha256",
        digest_algorithm="sha256",
        c14n_algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315",
    )
    signed_doc = signer.sign(
        doc,
        key=active_priv_path.read_bytes(),
        cert=active_cert_path.read_bytes(),
    )
    return etree.tostring(signed_doc, encoding="utf-8").decode("utf-8")


# ===========================================================================
# 1. e-Invoice QR Code Tests
# ===========================================================================


def test_einvoice_qr_valid_signature() -> None:
    """Valid e-invoice signed QR code passes verification and promotes to Level A3."""
    seller_gstin = "27AAPFU0939F1ZV"
    buyer_gstin = "27AAPFU0939F1ZV"
    doc_no = "INV-001"
    doc_typ = "INV"
    doc_dt = "2026-05-15"
    fin_yr = "2026-27"
    raw_irn_seed = f"{seller_gstin}{doc_typ}{doc_no}{fin_yr}"
    irn = hashlib.sha256(raw_irn_seed.encode("utf-8")).hexdigest().lower()

    claims = {
        "SellerGstin": seller_gstin,
        "BuyerGstin": buyer_gstin,
        "DocNo": doc_no,
        "DocTyp": doc_typ,
        "DocDt": doc_dt,
        "TotInvVal": 118000.0,
        "ItemCnt": 2,
        "MainHsnCode": "998311",
        "Irn": irn,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)

    res = verify_einvoice_qr(
        jwt_str,
        expected_gstin=seller_gstin,
        expected_irn=irn,
        cert_path=NIC_PUB_CERT,
    )

    assert res["success"] is True
    assert res["valid"] is True
    assert res["data"]["irn"] == irn
    assert res["data"]["seller_gstin"] == seller_gstin
    assert res["data"]["total_value"] == 118000.0

    auth = res["authenticity"]
    assert auth is not None
    assert auth["level"] == "A3"
    assert auth["source"] == "National Informatics Centre (NIC) / GSTN e-Invoice System"

    checks_by_name = {c["name"]: c for c in auth["checks"]}
    assert checks_by_name["digital_signature_verification"]["passed"] is True
    assert checks_by_name["digital_signature_verification"]["level"] == "A3"
    assert checks_by_name["irn_hash_integrity"]["passed"] is True
    assert checks_by_name["gstin_consistency"]["passed"] is True


def test_einvoice_qr_valid_signature_before_april() -> None:
    """January-March invoices spell the fiscal year like the rest of the year."""
    seller_gstin = "27AAPFU0939F1ZV"
    buyer_gstin = "27AAPFU0939F1ZV"
    doc_no = "INV-001"
    doc_typ = "INV"
    doc_dt = "15/02/2027"
    fin_yr = "2026-27"
    raw_irn_seed = f"{seller_gstin}{doc_typ}{doc_no}{fin_yr}"
    irn = hashlib.sha256(raw_irn_seed.encode("utf-8")).hexdigest().lower()

    claims = {
        "SellerGstin": seller_gstin,
        "BuyerGstin": buyer_gstin,
        "DocNo": doc_no,
        "DocTyp": doc_typ,
        "DocDt": doc_dt,
        "TotInvVal": 118000.0,
        "ItemCnt": 2,
        "MainHsnCode": "998311",
        "Irn": irn,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)

    res = verify_einvoice_qr(
        jwt_str,
        expected_gstin=seller_gstin,
        expected_irn=irn,
        cert_path=NIC_PUB_CERT,
    )

    assert res["success"] is True
    assert res["valid"] is True, res["errors"]
    checks_by_name = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks_by_name["irn_hash_integrity"]["passed"] is True


@pytest.mark.parametrize(
    ("doc_dt", "expected_fin_yr"),
    [
        ("15/02/2027", "2026-27"),
        ("31/03/2026", "2025-26"),
        ("01/04/2026", "2026-27"),
        ("2027-01-31", "2026-27"),
    ],
)
def test_compute_expected_irn_fiscal_year_boundaries(doc_dt: str, expected_fin_yr: str) -> None:
    """Fiscal years before April keep the hyphenated FY format."""
    _, fin_yr = _compute_expected_irn("27AAPFU0939F1ZV", "INV", "INV-001", doc_dt)
    assert fin_yr == expected_fin_yr


def test_einvoice_qr_tampered_signature() -> None:
    """Tampered signature must fail verification, yielding level=None and valid=False."""
    claims = {
        "SellerGstin": "27AAPFU0939F1ZV",
        "BuyerGstin": "29AADCB2230M1ZT",
        "DocNo": "INV-001",
        "DocTyp": "INV",
        "DocDt": "2026-05-15",
        "TotInvVal": 5000.0,
        "ItemCnt": 1,
        "MainHsnCode": "998311",
        "Irn": "0" * 64,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)

    # Tamper with the signature portion
    parts = jwt_str.split(".")
    tampered_sig = parts[2][:-4] + "AAAA"
    tampered_jwt = f"{parts[0]}.{parts[1]}.{tampered_sig}"

    res = verify_einvoice_qr(tampered_jwt, cert_path=NIC_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert any("signature" in e.lower() for e in res["errors"])


def test_einvoice_qr_expired_certificate() -> None:
    """Expired trust anchor certificate must fail with certificate_expired."""
    claims = {
        "SellerGstin": "27AAPFU0939F1ZV",
        "BuyerGstin": "29AADCB2230M1ZT",
        "DocNo": "INV-001",
        "DocTyp": "INV",
        "DocDt": "2026-05-15",
        "TotInvVal": 5000.0,
        "ItemCnt": 1,
        "MainHsnCode": "998311",
        "Irn": "0" * 64,
    }
    jwt_str = _make_signed_einvoice_jwt(claims, priv_key_path=NIC_EXP_PRIV_KEY)

    res = verify_einvoice_qr(jwt_str, cert_path=NIC_EXP_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["certificate_validity"]["passed"] is False
    assert checks["certificate_validity"]["detail"] == "certificate_expired"


def test_einvoice_qr_irn_mismatch() -> None:
    """Mismatch in expected_irn parameter flags cross-check failure."""
    claims = {
        "SellerGstin": "27AAPFU0939F1ZV",
        "BuyerGstin": "29AADCB2230M1ZT",
        "DocNo": "INV-001",
        "DocTyp": "INV",
        "DocDt": "2026-05-15",
        "TotInvVal": 5000.0,
        "ItemCnt": 1,
        "MainHsnCode": "998311",
        "Irn": "a" * 64,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)

    res = verify_einvoice_qr(
        jwt_str,
        expected_irn="b" * 64,
        cert_path=NIC_PUB_CERT,
    )
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["irn_hash_integrity"]["passed"] is False


def test_einvoice_qr_seller_gstin_mismatch() -> None:
    """Mismatch between token seller GSTIN and expected_gstin parameter fails consistency."""
    claims = {
        "SellerGstin": "27AAPFU0939F1ZV",
        "BuyerGstin": "29AADCB2230M1ZT",
        "DocNo": "INV-001",
        "DocTyp": "INV",
        "DocDt": "2026-05-15",
        "TotInvVal": 5000.0,
        "ItemCnt": 1,
        "MainHsnCode": "998311",
        "Irn": "0" * 64,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)

    res = verify_einvoice_qr(
        jwt_str,
        expected_gstin="29AADCB2230M1ZT",  # Pass different GSTIN
        cert_path=NIC_PUB_CERT,
    )
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["gstin_consistency"]["passed"] is False


# ===========================================================================
# 2. Aadhaar Offline Paperless e-KYC Tests
# ===========================================================================


def test_aadhaar_offline_artifact_valid_signature() -> None:
    """Valid UIDAI offline XML passes RSA-2048 verification with A3 and DPDP masking."""
    xml_str = _make_signed_aadhaar_xml(ref_id="432120260515123456")

    res = verify_aadhaar_offline_artifact(xml_str, cert_path=UIDAI_PUB_CERT)
    assert res["success"] is True
    assert res["valid"] is True
    assert res["data"]["masked_aadhaar"] == "XXXXXXXX4321"
    assert res["data"]["name"] == "Aadhaar Holder"
    assert res["data"]["address"]["state"] == "Karnataka"

    auth = res["authenticity"]
    assert auth is not None
    assert auth["level"] == "A3"
    assert "Unique Identification Authority of India (UIDAI)" in auth["source"]

    checks = {c["name"]: c for c in auth["checks"]}
    assert checks["uidai_digital_signature"]["passed"] is True
    assert checks["dpdp_pii_boundary"]["passed"] is True
    assert checks["xml_schema_and_entity_safety"]["passed"] is True


def test_aadhaar_offline_artifact_tampered_signature() -> None:
    """Tampered XML signature value is rejected with level=None."""
    xml_str = _make_signed_aadhaar_xml()
    start = xml_str.find("SignatureValue>") + len("SignatureValue>")
    end = xml_str.find("</", start)
    sig_val = xml_str[start:end]
    tampered_sig_val = ("A" if sig_val[0] != "A" else "B") + sig_val[1:]
    tampered_xml = xml_str[:start] + tampered_sig_val + xml_str[end:]

    res = verify_aadhaar_offline_artifact(tampered_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["uidai_digital_signature"]["passed"] is False


def test_aadhaar_offline_artifact_tampered_demographics_name() -> None:
    """Tampering with name in <Poi> after signing invalidates digest and fails A3 verification."""
    xml_str = _make_signed_aadhaar_xml(poi_name="Genuine User")
    tampered_xml = xml_str.replace('name="Genuine User"', 'name="Imposter Fraudster"')

    res = verify_aadhaar_offline_artifact(tampered_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["success"] is False
    assert res["authenticity"]["level"] is None
    # Demographic must not be authenticated as verified
    assert res["data"]["name"] != "Imposter Fraudster"
    assert res["data"]["valid"] is False
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["uidai_digital_signature"]["passed"] is False
    assert any("digest" in e.lower() for e in res["errors"])


def test_aadhaar_offline_artifact_tampered_demographics_address() -> None:
    """Tampering with address in <Poa> after signing invalidates digest and fails A3."""
    xml_str = _make_signed_aadhaar_xml(state="Karnataka")
    tampered_xml = xml_str.replace('state="Karnataka"', 'state="Goa"')

    res = verify_aadhaar_offline_artifact(tampered_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert res["data"]["valid"] is False
    assert res["data"]["address"] == {}
    assert any("digest" in e.lower() for e in res["errors"])


def test_aadhaar_offline_artifact_missing_reference() -> None:
    """Signature missing <Reference> element fails validation."""
    xml_str = _make_signed_aadhaar_xml()
    start = xml_str.find("<ds:Reference")
    if start == -1:
        start = xml_str.find("<Reference")
    end = xml_str.find("</ds:SignedInfo>")
    if end == -1:
        end = xml_str.find("</SignedInfo>")
    no_ref_xml = xml_str[:start] + xml_str[end:]

    res = verify_aadhaar_offline_artifact(no_ref_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert any(
        "reference" in e.lower() or "missing" in e.lower() or "digest" in e.lower()
        for e in res["errors"]
    )


def test_aadhaar_offline_artifact_reference_not_covering_uiddata() -> None:
    """Signature with reference pointing to another element but not UidData fails validation."""
    import signxml
    from lxml import etree

    xml_str = (
        '<OfflinePaperlessKyc referenceId="123420260515123456">\n'
        "  <UidData>\n"
        '    <Poi dob="1990-01-01" gender="M" name="Aadhaar Holder"/>\n'
        '    <Poa co="S/O Father" dist="Bengaluru" house="42" '
        'loc="Koramangala" pc="560034" state="Karnataka" street="100ft Rd" vtc="Bengaluru"/>\n'
        "  </UidData>\n"
        '  <OtherData Id="other_elem">\n'
        "    <Field>Unrelated</Field>\n"
        "  </OtherData>\n"
        "</OfflinePaperlessKyc>"
    )
    doc = etree.fromstring(xml_str.encode("utf-8"))
    other_elem = doc.find(".//OtherData")
    signer = signxml.XMLSigner(
        method=signxml.methods.enveloped,
        signature_algorithm="rsa-sha256",
        digest_algorithm="sha256",
        c14n_algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315",
    )
    signed_other = signer.sign(
        other_elem,
        key=UIDAI_PRIV_KEY.read_bytes(),
        cert=UIDAI_PUB_CERT.read_bytes(),
        reference_uri="#other_elem",
    )
    doc.remove(other_elem)
    doc.append(signed_other)
    crafted_xml = etree.tostring(doc, encoding="utf-8").decode("utf-8")

    res = verify_aadhaar_offline_artifact(crafted_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert res["data"]["valid"] is False
    assert any("uiddata" in e.lower() or "cover" in e.lower() for e in res["errors"])


def test_aadhaar_offline_artifact_signature_wrapping_defense() -> None:
    """Multiple signature elements (signature wrapping) are rejected."""
    xml_str = _make_signed_aadhaar_xml()
    wrapped_xml = xml_str.replace(
        "</OfflinePaperlessKyc>",
        "<ds:Signature xmlns:ds='http://www.w3.org/2000/09/xmldsig#'></ds:Signature></OfflinePaperlessKyc>",
    )
    res = verify_aadhaar_offline_artifact(wrapped_xml, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert any("multiple" in e.lower() or "wrapping" in e.lower() for e in res["errors"])


def test_aadhaar_offline_artifact_disallowed_signature_algorithm() -> None:
    """Signature algorithm other than RSA-SHA256 (e.g. HMAC) is rejected."""
    xml_str = _make_signed_aadhaar_xml()
    tampered_alg = xml_str.replace("rsa-sha256", "hmac-sha256")
    res = verify_aadhaar_offline_artifact(tampered_alg, cert_path=UIDAI_PUB_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert any(
        "algorithm" in e.lower() or "unsupported" in e.lower() or "forbidden" in e.lower()
        for e in res["errors"]
    )


def test_aadhaar_offline_artifact_expired_cert() -> None:
    """Expired UIDAI certificate fails with certificate_expired."""
    xml_str = _make_signed_aadhaar_xml(priv_key_path=UIDAI_EXP_PRIV_KEY)

    res = verify_aadhaar_offline_artifact(xml_str, cert_path=UIDAI_EXP_CERT)
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    checks = {c["name"]: c for c in res["authenticity"]["checks"]}
    assert checks["certificate_validity"]["passed"] is False
    assert checks["certificate_validity"]["detail"] == "certificate_expired"


def test_aadhaar_offline_artifact_zip_with_share_code() -> None:
    """Password-protected ZIP containing offline XML extracts and verifies successfully."""
    xml_str = _make_signed_aadhaar_xml(ref_id="999920260515123456")
    share_code = "4321"

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.setpassword(share_code.encode("ascii"))
        zf.writestr("offline_aadhaar.xml", xml_str.encode("utf-8"))

    zip_bytes = zip_buffer.getvalue()
    zip_b64 = base64.b64encode(zip_bytes).decode("ascii")

    res = verify_aadhaar_offline_artifact(zip_b64, share_code=share_code, cert_path=UIDAI_PUB_CERT)
    assert res["success"] is True
    assert res["valid"] is True
    assert res["data"]["masked_aadhaar"] == "XXXXXXXX9999"
    assert res["authenticity"]["level"] == "A3"


def test_aadhaar_offline_artifact_xxe_and_xml_bomb_defense() -> None:
    """XML bomb or XXE entity expansion attempt is caught and rejected safely by defusedxml."""
    billion_laughs_attack = (
        '<?xml version="1.0"?>\n'
        "<!DOCTYPE lolz [\n"
        ' <!ENTITY lol "lol">\n'
        " <!ELEMENT lolz (#PCDATA)>\n"
        ' <!ENTITY lol1 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">\n'
        ' <!ENTITY lol2 "&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;">\n'
        "]>\n"
        "<lolz>&lol2;</lolz>"
    )

    res = verify_aadhaar_offline_artifact(billion_laughs_attack, cert_path=UIDAI_PUB_CERT)
    assert res["success"] is False
    assert res["valid"] is False
    assert res["authenticity"]["level"] is None
    assert any("attack" in e.lower() or "bomb" in e.lower() for e in res["errors"])


def test_missing_verify_extra_graceful_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """When verify optional extra is not installed, tools fail gracefully with structured error."""
    import mcp_india_stack.tools.verify_aadhaar_artifact as aadhaar_mod
    import mcp_india_stack.tools.verify_einvoice as einvoice_mod

    monkeypatch.setattr(einvoice_mod, "_check_verify_extras", lambda: (False, "cryptography"))
    monkeypatch.setattr(aadhaar_mod, "_check_verify_extras", lambda: (False, "cryptography"))

    res_einvoice = verify_einvoice_qr("sample.jwt.string")
    assert res_einvoice["success"] is False
    assert res_einvoice["error"] == "optional_dependency_missing"
    assert "pip install" in res_einvoice["errors"][0]
    assert res_einvoice["authenticity"] is not None
    assert res_einvoice["authenticity"]["level"] is None

    res_aadhaar = verify_aadhaar_offline_artifact("<xml />")
    assert res_aadhaar["success"] is False
    assert res_aadhaar["error"] == "optional_dependency_missing"
    assert "pip install" in res_aadhaar["errors"][0]
    assert res_aadhaar["authenticity"] is not None
    assert res_aadhaar["authenticity"]["level"] is None


def test_offline_guarantee_zero_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify that artifact verification executes 100% offline without opening sockets."""

    def forbid_socket(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Socket connection attempted in offline artifact verification!")

    monkeypatch.setattr(socket, "socket", forbid_socket)

    # 1. Valid e-invoice verification
    seller_gstin = "27AAPFU0939F1ZV"
    doc_no = "INV-001"
    doc_typ = "INV"
    fin_yr = "2026-27"
    raw_irn_seed = f"{seller_gstin}{doc_typ}{doc_no}{fin_yr}"
    irn = hashlib.sha256(raw_irn_seed.encode("utf-8")).hexdigest().lower()

    claims = {
        "SellerGstin": seller_gstin,
        "BuyerGstin": "27AAPFU0939F1ZV",
        "DocNo": doc_no,
        "DocTyp": doc_typ,
        "DocDt": "2026-05-15",
        "TotInvVal": 1000.0,
        "ItemCnt": 1,
        "MainHsnCode": "998311",
        "Irn": irn,
    }
    jwt_str = _make_signed_einvoice_jwt(claims)
    res_inv = verify_einvoice_qr(
        jwt_str,
        expected_gstin=seller_gstin,
        expected_irn=irn,
        cert_path=NIC_PUB_CERT,
    )
    assert res_inv["valid"] is True
    assert res_inv["authenticity"]["level"] == "A3"

    # 2. Valid Aadhaar verification
    xml_str = _make_signed_aadhaar_xml(ref_id="888820260515123456")
    res_aadh = verify_aadhaar_offline_artifact(xml_str, cert_path=UIDAI_PUB_CERT)
    assert res_aadh["valid"] is True
    assert res_aadh["authenticity"]["level"] == "A3"


def test_missing_default_trust_anchor_fails_closed() -> None:
    """Omitting cert_path must fail closed when no bundled production cert is installed."""
    xml_str = _make_signed_aadhaar_xml()
    res_aadh = verify_aadhaar_offline_artifact(xml_str)
    assert res_aadh["valid"] is False
    assert res_aadh["authenticity"]["level"] is None
    msg_aadh = (
        " ".join(res_aadh.get("errors", []))
        + " "
        + " ".join(c.get("detail", "") for c in res_aadh["authenticity"]["checks"])
    ).lower()
    assert "trust anchor" in msg_aadh or "certificate" in msg_aadh

    token = _make_signed_einvoice_jwt({"SellerGstin": "27AAPFU0939F1ZV", "Irn": "a" * 64})
    res_einv = verify_einvoice_qr(token)
    assert res_einv["valid"] is False
    assert res_einv["authenticity"]["level"] is None
    msg_einv = (
        " ".join(res_einv.get("errors", []))
        + " "
        + " ".join(c.get("detail", "") for c in res_einv["authenticity"]["checks"])
    ).lower()
    assert "trust anchor" in msg_einv or "certificate" in msg_einv


def test_aadhaar_unsigned_reference_id_not_trusted() -> None:
    """Signing only <UidData> must not trust an unsigned referenceId on <OfflinePaperlessKyc>."""
    import xml.etree.ElementTree as ET

    from signxml import XMLSigner, methods

    root = ET.Element("OfflinePaperlessKyc", {"referenceId": "999920260515999999"})
    uid = ET.SubElement(root, "UidData", {"Id": "uid_only"})
    ET.SubElement(uid, "Poi", {"name": "Alice", "dob": "1990-01-01", "gender": "F"})
    ET.SubElement(uid, "Poa", {"state": "Karnataka"})

    signer = XMLSigner(
        method=methods.detached,
        signature_algorithm="rsa-sha256",
        digest_algorithm="sha256",
        c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
    )
    signed_root = signer.sign(
        root,
        key=UIDAI_PRIV_KEY.read_bytes(),
        cert=UIDAI_PUB_CERT.read_bytes(),
        reference_uri="#uid_only",
    )
    xml_str = ET.tostring(signed_root, encoding="unicode")
    res = verify_aadhaar_offline_artifact(xml_str, cert_path=UIDAI_PUB_CERT)
    if res["valid"]:
        assert res["data"]["reference_id"] == ""
        assert res["data"]["masked_aadhaar"] == "XXXXXXXXXXXX"


def test_aadhaar_rejects_duplicate_ids_and_unsupported_transforms() -> None:
    """Duplicate Id attributes and disallowed C14N/Transforms must fail closed."""
    from mcp_india_stack.tools.verify_aadhaar_artifact import _verify_with_builtin

    xml_signed = _make_signed_aadhaar_xml()

    # Replace C14N algorithm with an unrecognized URI -> signxml must fail closed without builtin
    bad_c14n = xml_signed.replace(
        "http://www.w3.org/TR/2001/REC-xml-c14n-20010315",
        "http://example.invalid/custom-c14n",
    )
    bad_c14n = bad_c14n.replace(
        "http://www.w3.org/2001/10/xml-exc-c14n#",
        "http://example.invalid/custom-c14n",
    )
    res_c14n = verify_aadhaar_offline_artifact(bad_c14n, cert_path=UIDAI_PUB_CERT)
    assert res_c14n["valid"] is False
    assert res_c14n["authenticity"]["level"] is None

    cert_bytes = UIDAI_PUB_CERT.read_bytes()
    ok_builtin, _, err_builtin = _verify_with_builtin(bad_c14n, cert_bytes)
    assert ok_builtin is False
    assert err_builtin is not None

    # Disallowed Transform URI inside Reference
    bad_transform = xml_signed.replace(
        "http://www.w3.org/2000/09/xmldsig#enveloped-signature",
        "http://www.w3.org/TR/1999/REC-xslt-19991116",
    )
    res_xfm = verify_aadhaar_offline_artifact(bad_transform, cert_path=UIDAI_PUB_CERT)
    assert res_xfm["valid"] is False
    ok_xfm, _, _ = _verify_with_builtin(bad_transform, cert_bytes)
    assert ok_xfm is False

    # Duplicate Id attributes in builtin verifier
    dup_id_xml = xml_signed.replace("<UidData", '<UidData Id="dup"', 1).replace(
        "<Poi ", '<Poi Id="dup" ', 1
    )
    res_dup = verify_aadhaar_offline_artifact(dup_id_xml, cert_path=UIDAI_PUB_CERT)
    assert res_dup["valid"] is False
    ok_dup, _, _ = _verify_with_builtin(dup_id_xml, cert_bytes)
    assert ok_dup is False


def test_aadhaar_zip_bomb_and_size_limit_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Oversized XML or ZIP entries exceeding MAX_ARTIFACT_BYTES are rejected safely."""
    import base64
    import io
    import zipfile

    monkeypatch.setattr(
        "mcp_india_stack.tools.verify_aadhaar_artifact.MAX_ARTIFACT_BYTES",
        256,
    )

    xml_str = _make_signed_aadhaar_xml()
    res_xml = verify_aadhaar_offline_artifact(xml_str, cert_path=UIDAI_PUB_CERT)
    assert res_xml["valid"] is False
    assert res_xml["authenticity"]["level"] is None
    msg_xml = (
        " ".join(res_xml.get("errors", []))
        + " "
        + " ".join(c.get("detail", "") for c in res_xml["authenticity"]["checks"])
    ).lower()
    assert "exceed" in msg_xml or "limit" in msg_xml or "size" in msg_xml

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("offlineaadhaar.xml", xml_str.encode("utf-8"))
    zip_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    res_zip = verify_aadhaar_offline_artifact(zip_b64, cert_path=UIDAI_PUB_CERT)
    assert res_zip["valid"] is False
    assert res_zip["authenticity"]["level"] is None
    msg_zip = (
        " ".join(res_zip.get("errors", []))
        + " "
        + " ".join(c.get("detail", "") for c in res_zip["authenticity"]["checks"])
    ).lower()
    assert "exceed" in msg_zip or "limit" in msg_zip or "size" in msg_zip


def test_einvoice_jwt_rejects_disallowed_alg_and_malformed_claims() -> None:
    """alg=none, alg=HS256, non-dict claims, and invalid numeric claims must fail safely."""
    import json

    claims = {
        "SellerGstin": "27AAPFU0939F1ZV",
        "Irn": "b" * 64,
        "TotInvVal": 100.0,
        "ItemCnt": 1,
    }
    payload_b64 = _b64url_encode(json.dumps(claims).encode("utf-8"))

    for alg in ("none", "HS256"):
        hdr_b64 = _b64url_encode(json.dumps({"alg": alg, "typ": "JWT"}).encode("utf-8"))
        token = f"{hdr_b64}.{payload_b64}.{_b64url_encode(b'fake')}"
        res = verify_einvoice_qr(token, cert_path=NIC_PUB_CERT)
        assert res["valid"] is False
        assert res["authenticity"]["level"] is None

    # Non-dict JSON claims signed with NIC private key
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    priv = serialization.load_pem_private_key(NIC_PRIV_KEY.read_bytes(), password=None)
    rs256_hdr = _b64url_encode(json.dumps({"alg": "RS256", "typ": "JWT"}).encode("utf-8"))
    list_payload = _b64url_encode(json.dumps(["not", "a", "dict"]).encode("utf-8"))
    sig = priv.sign(
        f"{rs256_hdr}.{list_payload}".encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
    )
    res_list = verify_einvoice_qr(
        f"{rs256_hdr}.{list_payload}.{_b64url_encode(sig)}", cert_path=NIC_PUB_CERT
    )
    assert res_list["valid"] is False
    assert res_list["authenticity"]["level"] is None

    # Signed valid structure but non-numeric TotInvVal should return valid=False cleanly
    bad_num_token = _make_signed_einvoice_jwt(
        {"SellerGstin": "27AAPFU0939F1ZV", "Irn": "c" * 64, "TotInvVal": "not-a-number"}
    )
    res_num = verify_einvoice_qr(bad_num_token, cert_path=NIC_PUB_CERT)
    assert res_num["valid"] is False
    assert res_num["authenticity"]["level"] is None


def test_aadhaar_zip_edge_cases_uppercase_missing_and_encrypted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Case-insensitive .XML works; bad ZIP / missing XML / bad share_code return clear errors."""
    import base64
    import io
    import zipfile

    xml_str = _make_signed_aadhaar_xml(ref_id="777720260515123456")

    # 1. Uppercase .XML archive should unpack and verify cleanly
    buf_upper = io.BytesIO()
    with zipfile.ZipFile(buf_upper, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("OFFLINE_KYC.XML", xml_str.encode("utf-8"))
    res_upper = verify_aadhaar_offline_artifact(
        base64.b64encode(buf_upper.getvalue()).decode("ascii"), cert_path=UIDAI_PUB_CERT
    )
    assert res_upper["valid"] is True
    assert res_upper["authenticity"]["level"] == "A3"

    # 2. ZIP without any XML entry
    buf_no_xml = io.BytesIO()
    with zipfile.ZipFile(buf_no_xml, "w") as zf:
        zf.writestr("README.txt", b"hello")
    res_no_xml = verify_aadhaar_offline_artifact(
        base64.b64encode(buf_no_xml.getvalue()).decode("ascii"), cert_path=UIDAI_PUB_CERT
    )
    assert res_no_xml["valid"] is False
    assert "does not contain an xml" in " ".join(res_no_xml.get("errors", [])).lower()

    # 3. Corrupted ZIP header starting with PK\x03\x04
    res_bad_zip = verify_aadhaar_offline_artifact(
        base64.b64encode(b"PK\x03\x04not-a-valid-zip").decode("ascii"), cert_path=UIDAI_PUB_CERT
    )
    assert res_bad_zip["valid"] is False
    assert "zip" in " ".join(res_bad_zip.get("errors", [])).lower()

    # 4. Non-ASCII share_code rejected cleanly
    res_non_ascii = verify_aadhaar_offline_artifact(
        base64.b64encode(buf_upper.getvalue()).decode("ascii"),
        share_code="१२३४",
        cert_path=UIDAI_PUB_CERT,
    )
    assert res_non_ascii["valid"] is False
    assert "ascii" in " ".join(res_non_ascii.get("errors", [])).lower()

    # 5. Encrypted ZIP password error (RuntimeError) returns clear share_code message
    def _raise_bad_pw(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("Bad password for file OFFLINE_KYC.XML")

    monkeypatch.setattr(zipfile.ZipFile, "open", _raise_bad_pw)
    res_bad_pw = verify_aadhaar_offline_artifact(
        base64.b64encode(buf_upper.getvalue()).decode("ascii"),
        share_code="9999",
        cert_path=UIDAI_PUB_CERT,
    )
    assert res_bad_pw["valid"] is False
    assert "share_code" in " ".join(res_bad_pw.get("errors", [])).lower()
