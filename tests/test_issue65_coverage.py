"""Offline unit tests closing coverage gaps tracked in issue #65.

Covers:
1. All 19 MCP tool wrappers and error paths in ``registrations/legal.py``.
2. Prefix lookups, missing/empty/corrupt DB paths, and ``_flatten`` in
   ``tools/court_establishment.py``.
3. ``ProviderStatus`` and ``ProviderResult.to_dict()`` in
   ``authenticity/providers/models.py``.
4. Builtin XML-DSig verifier, certificate validity, ``signxml``/``defusedxml``
   absent fallbacks, and artifact unpacking edge cases in
   ``tools/verify_aadhaar_artifact.py`` (using ephemeral in-memory keys/certs).
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import io
import json
import socket
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.x509.oid import NameOID

from mcp_india_stack.authenticity.providers.models import ProviderResult, ProviderStatus
from mcp_india_stack.registrations import legal as legal_reg
from mcp_india_stack.tools import court_establishment as court_mod
from mcp_india_stack.tools import verify_aadhaar_artifact as aadhaar_mod

# ---------------------------------------------------------------------------
# Helpers: ephemeral in-memory certificates & canonical XML-DSig builder
# ---------------------------------------------------------------------------


def _ephemeral_rsa_cert_and_key(
    *,
    not_before_offset_days: int = -1,
    not_after_offset_days: int = 365,
) -> tuple[rsa.RSAPrivateKey, bytes]:
    """Generate an ephemeral RSA-2048 private key and self-signed PEM certificate."""
    priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
            x509.NameAttribute(NameOID.COMMON_NAME, "MCP-India-Stack Ephemeral Test Anchor"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(priv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now + datetime.timedelta(days=not_before_offset_days))
        .not_valid_after(now + datetime.timedelta(days=not_after_offset_days))
        .sign(priv_key, hashes.SHA256())
    )
    return priv_key, cert.public_bytes(serialization.Encoding.PEM)


def _ephemeral_ec_cert() -> bytes:
    """Generate an ephemeral non-RSA (EC P-256) self-signed PEM certificate."""
    priv_key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "MCP-India-Stack Ephemeral EC Anchor")]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(priv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .sign(priv_key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM)


def _build_signed_xml_builtin(
    priv_key: rsa.RSAPrivateKey,
    *,
    ref_id: str = "432120260515123456",
    uri: str = "",
    uid_id: str = "uid_data_1",
    extra_element: str = "",
    digest_override: str | None = None,
    sig_override: str | None = None,
) -> str:
    """Build a valid RSA-SHA256 enveloped XML-DSig string for the builtin verifier."""
    ET.register_namespace("ds", "http://www.w3.org/2000/09/xmldsig#")
    uid_attr = f' Id="{uid_id}"' if uid_id else ""
    body_xml = (
        f'<OfflinePaperlessKyc referenceId="{ref_id}">'
        f"<UidData{uid_attr}>"
        '<Poi dob="1990-01-01" gender="M" name="Test Citizen"/>'
        '<Poa co="S/O Guardian" dist="Pune" house="1" loc="Shivajinagar" '
        'pc="411005" state="Maharashtra" street="FC Road" vtc="Pune"/>'
        "</UidData>"
        f"{extra_element}"
        "</OfflinePaperlessKyc>"
    )
    doc = ET.fromstring(body_xml)
    if uri == "":
        target = doc
    elif uri.startswith("#"):
        tid = uri[1:]
        target = next(
            el for el in doc.iter() if tid in (el.attrib.get("Id"), el.attrib.get("referenceId"))
        )
    else:
        target = doc

    c14n_target = ET.canonicalize(ET.tostring(target, encoding="utf-8")).encode("utf-8")
    digest_b64 = digest_override or base64.b64encode(hashlib.sha256(c14n_target).digest()).decode(
        "ascii"
    )

    signed_info_xml = (
        '<ds:SignedInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#">'
        '<ds:CanonicalizationMethod Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315"/>'
        '<ds:SignatureMethod Algorithm="http://www.w3.org/2000/09/xmldsig#rsa-sha256"/>'
        f'<ds:Reference URI="{uri}">'
        "<ds:Transforms>"
        '<ds:Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>'
        "</ds:Transforms>"
        '<ds:DigestMethod Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>'
        f"<ds:DigestValue>{digest_b64}</ds:DigestValue>"
        "</ds:Reference>"
        "</ds:SignedInfo>"
    )
    signed_info_elem = ET.fromstring(signed_info_xml)
    c14n_si = ET.canonicalize(ET.tostring(signed_info_elem, encoding="utf-8")).encode("utf-8")
    sig_bytes = priv_key.sign(c14n_si, padding.PKCS1v15(), hashes.SHA256())
    sig_b64 = sig_override or base64.b64encode(sig_bytes).decode("ascii")

    sig_block = (
        '<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#">'
        f"{signed_info_xml}"
        f"<ds:SignatureValue>{sig_b64}</ds:SignatureValue>"
        "</ds:Signature>"
    )
    return body_xml.replace("</OfflinePaperlessKyc>", f"{sig_block}</OfflinePaperlessKyc>")


# ---------------------------------------------------------------------------
# 1. registrations/legal.py — all 19 wrappers + error branches
# ---------------------------------------------------------------------------


_LEGAL_WRAPPER_CASES: list[tuple[Callable[..., dict[str, Any]], str, dict[str, Any]]] = [
    (legal_reg.decode_cnr_number, "core_decode_cnr_number", {"cnr": "DLCT010012342024"}),
    (
        legal_reg.lookup_court_establishment_code,
        "core_lookup_court_establishment_code",
        {"code": "DLCT"},
    ),
    (legal_reg.lookup_ipc_section, "core_lookup_ipc_section", {"section": "420"}),
    (legal_reg.lookup_bns_section, "core_lookup_bns_section", {"section": "103"}),
    (legal_reg.lookup_crpc_section, "core_lookup_crpc_section", {"section": "154"}),
    (legal_reg.lookup_bnss_section, "core_lookup_bnss_section", {"section": "173"}),
    (
        legal_reg.lookup_evidence_act_section,
        "core_lookup_evidence_act_section",
        {"section": "65B"},
    ),
    (legal_reg.lookup_bsa_section, "core_lookup_bsa_section", {"section": "63"}),
    (
        legal_reg.decode_ipc_bns_crosswalk,
        "core_decode_ipc_bns_crosswalk",
        {"section": "302", "from_act": "IPC"},
    ),
    (
        legal_reg.calculate_limitation_deadline,
        "core_calculate_limitation_deadline",
        {"suit_type": "payment of money", "cause_of_action_date": "2024-01-15"},
    ),
    (
        legal_reg.calculate_court_fee,
        "core_calculate_court_fee",
        {"state_code": "MH", "suit_value": 500000.0, "suit_type": "money"},
    ),
    (
        legal_reg.calculate_stamp_duty,
        "core_calculate_stamp_duty",
        {
            "state_code": "MH",
            "instrument_type": "sale_deed",
            "transaction_value": 5000000.0,
        },
    ),
    (
        legal_reg.calculate_rti_fee,
        "core_calculate_rti_fee",
        {"state_code": "central", "applicant_category": "general"},
    ),
    (
        legal_reg.calculate_rti_deadline,
        "core_calculate_rti_deadline",
        {"filed_date": "2026-01-10"},
    ),
    (
        legal_reg.calculate_rti_penalty_estimate,
        "core_calculate_rti_penalty_estimate",
        {"due_date": "2026-01-10", "response_received_date": "2026-01-25"},
    ),
    (
        legal_reg.draft_rti_application,
        "core_draft_rti_application",
        {
            "pio_office": "PIO, Ministry of Finance",
            "subject": "Budget allocation details",
            "information_sought": ["Copies of FY2025-26 circular"],
            "applicant_category": "general",
        },
    ),
    (
        legal_reg.draft_first_appeal,
        "core_draft_first_appeal",
        {
            "original_application_ref": "RTI/2026/001",
            "grounds": ["No response within 30 days"],
        },
    ),
    (
        legal_reg.draft_second_appeal,
        "core_draft_second_appeal",
        {
            "original_application_ref": "RTI/2026/001",
            "grounds": ["No order passed by First Appellate Authority"],
        },
    ),
    (
        legal_reg.get_regulatory_deadlines,
        "core_get_regulatory_deadlines",
        {"category": "GST"},
    ),
]


@pytest.mark.parametrize(("wrapper", "core_attr", "kwargs"), _LEGAL_WRAPPER_CASES)
def test_legal_wrapper_success_and_exception(
    monkeypatch: pytest.MonkeyPatch,
    wrapper: Callable[..., dict[str, Any]],
    core_attr: str,
    kwargs: dict[str, Any],
) -> None:
    """Every wrapper in registrations/legal.py returns a dict and handles exceptions."""
    res = wrapper(**kwargs)
    assert isinstance(res, dict)
    assert "success" in res

    def _raise_boom(*args: Any, **kw: Any) -> dict[str, Any]:
        raise RuntimeError("simulated core failure")

    monkeypatch.setattr(legal_reg, core_attr, _raise_boom)
    err_res = wrapper(**kwargs)
    assert err_res["success"] is False
    assert any("simulated core failure" in e for e in err_res["errors"])


# ---------------------------------------------------------------------------
# 2. tools/court_establishment.py — prefix, missing/empty/corrupt DB, _flatten
# ---------------------------------------------------------------------------


def test_court_establishment_prefix_and_unknown() -> None:
    """Prefix lookups (len <= 3) return matching courts; unknown prefixes/codes fail."""
    court_mod._load_court_establishments.cache_clear()
    prefix_res = court_mod.lookup_court_establishment_code("mh")
    assert prefix_res["success"] is True
    assert prefix_res["match_type"] == "prefix"
    assert prefix_res["count"] == len(prefix_res["courts"])
    assert prefix_res["count"] > 0
    assert all(c["code"].startswith("MH") for c in prefix_res["courts"])

    miss_prefix = court_mod.lookup_court_establishment_code("ZZ")
    assert miss_prefix["success"] is False
    assert "ZZ" in miss_prefix["errors"][0]

    miss_exact = court_mod.lookup_court_establishment_code("ZZZZ")
    assert miss_exact["success"] is False
    assert "ZZZZ" in miss_exact["errors"][0]


def test_court_establishment_missing_and_empty_db(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing JSON file returns empty dict and emits warning without crashing."""
    court_mod._load_court_establishments.cache_clear()
    try:
        monkeypatch.setattr(Path, "exists", lambda self: False)
        assert court_mod._load_court_establishments() == {}
        res = court_mod.lookup_court_establishment_code("MH")
        assert res["success"] is False
        assert any("not found or empty" in w for w in res["warnings"])
    finally:
        court_mod._load_court_establishments.cache_clear()


def test_court_establishment_corrupt_json_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Corrupt JSON in the court establishments file raises JSONDecodeError."""
    court_mod._load_court_establishments.cache_clear()
    try:
        monkeypatch.setattr(Path, "exists", lambda self: True)
        monkeypatch.setattr(Path, "read_text", lambda self, encoding="utf-8": "{not-json")
        with pytest.raises(json.JSONDecodeError):
            court_mod._load_court_establishments()
    finally:
        court_mod._load_court_establishments.cache_clear()


def test_court_establishment_flatten_non_dict_data() -> None:
    """_flatten leaves envelope intact when 'data' is missing or not a dict."""
    assert court_mod._flatten({"success": False}) == {"success": False}
    assert court_mod._flatten({"success": True, "data": ["x"]}) == {
        "success": True,
        "data": ["x"],
    }


# ---------------------------------------------------------------------------
# 3. authenticity/providers/models.py — ProviderStatus & ProviderResult.to_dict
# ---------------------------------------------------------------------------


def test_provider_result_to_dict_combinations() -> None:
    """ProviderResult.to_dict() emits optional fields accurately including falsy 0."""
    minimal = ProviderResult(status=ProviderStatus.ACTIVE, as_of="2026-12-01")
    assert minimal.registry_status == "ACTIVE"
    d_min = minimal.to_dict()
    assert d_min == {
        "status": "ACTIVE",
        "registry_status": "ACTIVE",
        "details": {},
        "source": "Unknown Provider",
        "as_of": "2026-12-01",
    }
    assert "raw_evidence" not in d_min
    assert "error_message" not in d_min
    assert "rate_limit_remaining" not in d_min

    full = ProviderResult(
        status=ProviderStatus.ERROR,
        registry_status="",
        details={"code": 503},
        raw_evidence={"upstream": "timeout"},
        source="MockRegistry",
        as_of="2026-12-02",
        error_message="service unavailable",
        rate_limit_remaining=0,
    )
    assert full.to_dict() == {
        "status": "ERROR",
        "registry_status": "ERROR",
        "details": {"code": 503},
        "source": "MockRegistry",
        "as_of": "2026-12-02",
        "raw_evidence": {"upstream": "timeout"},
        "error_message": "service unavailable",
        "rate_limit_remaining": 0,
    }

    custom = ProviderResult(
        status=ProviderStatus.INACTIVE,
        registry_status="DORMANT",
        error_message="",
    )
    d_custom = custom.to_dict()
    assert d_custom["registry_status"] == "DORMANT"
    assert "error_message" not in d_custom


# ---------------------------------------------------------------------------
# 4. tools/verify_aadhaar_artifact.py — builtin XML-DSig & edge branches
# ---------------------------------------------------------------------------


def test_builtin_verifier_empty_and_id_uri_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Builtin XML-DSig verifier validates both URI='' and URI='#id' offline."""

    def _forbid_socket(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Socket connection forbidden in offline test")

    monkeypatch.setattr(socket, "socket", _forbid_socket)
    priv_key, cert_bytes = _ephemeral_rsa_cert_and_key()

    xml_empty = _build_signed_xml_builtin(priv_key, uri="")
    ok, node, err = aadhaar_mod._verify_with_builtin(xml_empty, cert_bytes)
    assert ok is True and node is not None and err is None

    xml_id = _build_signed_xml_builtin(priv_key, uri="#uid_data_1", uid_id="uid_data_1")
    ok_id, node_id, err_id = aadhaar_mod._verify_with_builtin(xml_id, cert_bytes)
    assert ok_id is True and node_id is not None and err_id is None

    # Stdlib ElementTree demographics extraction path (no .xpath)
    ref_id, masked, name, dob, gender, addr = aadhaar_mod._extract_demographics(node_id)
    assert ref_id == "432120260515123456"
    assert masked == "XXXXXXXX4321"
    assert name == "Test Citizen"
    assert dob == "1990-01-01"
    assert gender == "M"
    assert addr["state"] == "Maharashtra"
    assert aadhaar_mod._extract_demographics(None) == ("", "", "", "", "", {})


def test_builtin_verifier_defusedxml_absent_and_bomb(monkeypatch: pytest.MonkeyPatch) -> None:
    """With defusedxml absent, valid XML succeeds and DTD/ENTITY payloads are blocked."""
    priv_key, cert_bytes = _ephemeral_rsa_cert_and_key()
    monkeypatch.setitem(sys.modules, "defusedxml", None)
    monkeypatch.setitem(sys.modules, "defusedxml.ElementTree", None)

    valid_xml = _build_signed_xml_builtin(priv_key, uri="")
    ok, _, err = aadhaar_mod._verify_with_builtin(valid_xml, cert_bytes)
    assert ok is True and err is None

    bomb_xml = '<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "boom">]><a>&x;</a>'
    ok_bomb, _, err_bomb = aadhaar_mod._verify_with_builtin(bomb_xml, cert_bytes)
    assert ok_bomb is False
    assert err_bomb is not None and "Security violation" in err_bomb

    # Malformed XML when defusedxml is absent hits end-to-end error envelope in main tool.
    res_bad = aadhaar_mod.verify_aadhaar_offline_artifact("<unclosed>")
    assert res_bad["valid"] is False
    assert res_bad["authenticity"]["level"] is None


def test_builtin_verifier_defusedxml_parse_error() -> None:
    """Malformed XML returns parse error from _verify_with_builtin."""
    _, cert_bytes = _ephemeral_rsa_cert_and_key()
    ok, _, err = aadhaar_mod._verify_with_builtin("<broken>", cert_bytes)
    assert ok is False
    assert err is not None and "XML parse error" in err


def test_builtin_verifier_uri_digest_and_structure_errors() -> None:
    """Exercise negative URI, digest, coverage, and signature structure branches."""
    priv_key, cert_bytes = _ephemeral_rsa_cert_and_key()
    root = ET.fromstring('<OfflinePaperlessKyc><UidData Id="u1"/></OfflinePaperlessKyc>')

    # _canonicalize_target errors
    assert aadhaar_mod._canonicalize_target("#missing", root)[2] is not None
    assert aadhaar_mod._canonicalize_target("http://example.invalid/ref", root)[2] is not None

    # Tampered digest & invalid base64 digest
    bad_digest_xml = _build_signed_xml_builtin(
        priv_key,
        digest_override=base64.b64encode(b"x" * 32).decode("ascii"),
    )
    ok_d, _, err_d = aadhaar_mod._verify_with_builtin(bad_digest_xml, cert_bytes)
    assert ok_d is False and err_d is not None and "digest mismatch" in err_d.lower()

    bad_b64_xml = _build_signed_xml_builtin(priv_key, digest_override="!!!not-base64!!!")
    ok_b, _, err_b = aadhaar_mod._verify_with_builtin(bad_b64_xml, cert_bytes)
    assert ok_b is False and err_b is not None

    # Missing DigestMethod, empty DigestValue, disallowed DigestMethod
    valid_xml = _build_signed_xml_builtin(priv_key)
    for needle, repl in [
        ('<ds:DigestMethod Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>', ""),
        (
            "http://www.w3.org/2001/04/xmlenc#sha256",
            "http://www.w3.org/2000/09/xmldsig#sha1",
        ),
    ]:
        ok_m, _, err_m = aadhaar_mod._verify_with_builtin(
            valid_xml.replace(needle, repl), cert_bytes
        )
        assert ok_m is False and err_m is not None

    empty_dv = ET.fromstring(valid_xml)
    dv = next(el for el in empty_dv.iter() if aadhaar_mod._local_tag(el.tag) == "DigestValue")
    dv.text = "   "
    ok_ev, _, err_ev = aadhaar_mod._verify_with_builtin(
        ET.tostring(empty_dv, encoding="unicode"), cert_bytes
    )
    assert ok_ev is False and err_ev is not None and "DigestValue" in err_ev

    # Missing Signature, SignedInfo, SignatureValue, Reference, disallowed SignatureMethod
    no_sig = "<OfflinePaperlessKyc><UidData/></OfflinePaperlessKyc>"
    assert aadhaar_mod._verify_with_builtin(no_sig, cert_bytes)[0] is False

    dup_sig = valid_xml.replace(
        "</OfflinePaperlessKyc>",
        '<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#"/></OfflinePaperlessKyc>',
    )
    assert aadhaar_mod._verify_with_builtin(dup_sig, cert_bytes)[0] is False

    no_si = ET.fromstring(valid_xml)
    sig_el = next(el for el in no_si.iter() if aadhaar_mod._local_tag(el.tag) == "Signature")
    si_el = next(el for el in sig_el if aadhaar_mod._local_tag(el.tag) == "SignedInfo")
    sig_el.remove(si_el)
    assert (
        aadhaar_mod._verify_with_builtin(ET.tostring(no_si, encoding="unicode"), cert_bytes)[0]
        is False
    )

    no_sv = ET.fromstring(valid_xml)
    sv_el = next(el for el in no_sv.iter() if aadhaar_mod._local_tag(el.tag) == "SignatureValue")
    sv_el.text = "  "
    assert (
        aadhaar_mod._verify_with_builtin(ET.tostring(no_sv, encoding="unicode"), cert_bytes)[0]
        is False
    )

    bad_sig_alg = valid_xml.replace("rsa-sha256", "hmac-sha256")
    assert aadhaar_mod._verify_with_builtin(bad_sig_alg, cert_bytes)[0] is False

    no_ref = ET.fromstring(valid_xml)
    si_node = next(el for el in no_ref.iter() if aadhaar_mod._local_tag(el.tag) == "SignedInfo")
    ref_node = next(el for el in si_node if aadhaar_mod._local_tag(el.tag) == "Reference")
    si_node.remove(ref_node)
    assert (
        aadhaar_mod._verify_with_builtin(ET.tostring(no_ref, encoding="unicode"), cert_bytes)[0]
        is False
    )

    # Reference pointing only to unrelated element (does not cover <UidData>)
    uncovered = _build_signed_xml_builtin(
        priv_key,
        uri="#other_1",
        extra_element='<Other Id="other_1">x</Other>',
    )
    ok_u, _, err_u = aadhaar_mod._verify_with_builtin(uncovered, cert_bytes)
    assert ok_u is False and err_u is not None and "UidData" in err_u


def test_verify_signed_info_rsa_non_rsa_and_invalid_sig() -> None:
    """_verify_signed_info_rsa rejects non-RSA keys, bad base64, and wrong signatures."""
    priv_key, rsa_cert = _ephemeral_rsa_cert_and_key()
    ec_cert = _ephemeral_ec_cert()
    signed_xml = _build_signed_xml_builtin(priv_key)
    root = ET.fromstring(signed_xml)
    signed_info = next(el for el in root.iter() if aadhaar_mod._local_tag(el.tag) == "SignedInfo")
    sig_val = next(el for el in root.iter() if aadhaar_mod._local_tag(el.tag) == "SignatureValue")

    ok_ec, err_ec = aadhaar_mod._verify_signed_info_rsa(signed_info, sig_val.text or "", ec_cert)
    assert ok_ec is False and err_ec == "Trust anchor must be an RSA public key"

    ok_b64, err_b64 = aadhaar_mod._verify_signed_info_rsa(signed_info, "!!!bad!!!", rsa_cert)
    assert ok_b64 is False and err_b64 == "Invalid base64 in SignatureValue"

    ok_bad, err_bad = aadhaar_mod._verify_signed_info_rsa(
        signed_info, base64.b64encode(b"\x00" * 256).decode("ascii"), rsa_cert
    )
    assert ok_bad is False and err_bad is not None and "verification failed" in err_bad.lower()


def test_verify_aadhaar_signxml_absent_and_not_yet_valid_cert(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Exercise end-to-end builtin fallback (signxml absent) and not-yet-valid certs."""
    priv_key, cert_bytes = _ephemeral_rsa_cert_and_key()
    cert_file = tmp_path / "active.pem"
    cert_file.write_bytes(cert_bytes)

    monkeypatch.setitem(sys.modules, "signxml", None)
    signed_xml = _build_signed_xml_builtin(priv_key, uri="")
    res_ok = aadhaar_mod.verify_aadhaar_offline_artifact(signed_xml, cert_path=cert_file)
    assert res_ok["success"] is True
    assert res_ok["valid"] is True
    assert res_ok["authenticity"]["level"] == "A3"

    # Base64-encoded plain XML unpack path
    b64_xml = base64.b64encode(signed_xml.encode("utf-8")).decode("ascii")
    res_b64 = aadhaar_mod.verify_aadhaar_offline_artifact(b64_xml, cert_path=cert_file)
    assert res_b64["valid"] is True

    # Not-yet-valid certificate branch (not_valid_before_utc)
    future_key, future_cert_bytes = _ephemeral_rsa_cert_and_key(
        not_before_offset_days=10, not_after_offset_days=30
    )
    future_cert = tmp_path / "future.pem"
    future_cert.write_bytes(future_cert_bytes)
    future_xml = _build_signed_xml_builtin(future_key, uri="")
    res_future = aadhaar_mod.verify_aadhaar_offline_artifact(future_xml, cert_path=future_cert)
    assert res_future["valid"] is False
    checks = {c["name"]: c for c in res_future["authenticity"]["checks"]}
    assert checks["certificate_validity"]["passed"] is False
    assert checks["certificate_validity"]["detail"] == "certificate_not_yet_valid"

    # Explicit missing cert_path branch
    res_missing = aadhaar_mod.verify_aadhaar_offline_artifact(
        signed_xml, cert_path=tmp_path / "missing.pem"
    )
    assert res_missing["valid"] is False
    assert any("not found" in e.lower() for e in res_missing["errors"])


def test_unpack_raw_artifact_edge_cases() -> None:
    """Cover invalid base64, non-ASCII share code, bad ZIP, and ZIP without XML."""
    # Invalid base64 falls through to raw string
    assert aadhaar_mod._unpack_raw_artifact("not!valid!b64", "", None) == "not!valid!b64"

    # Corrupt ZIP header starting with PK\x03\x04
    bad_zip_b64 = base64.b64encode(b"PK\x03\x04corrupt").decode("ascii")
    with pytest.raises(ValueError, match="Malformed UIDAI ZIP"):
        aadhaar_mod._unpack_raw_artifact(bad_zip_b64, "", None)

    # Non-ASCII share code on ZIP
    with pytest.raises(ValueError, match="ASCII"):
        aadhaar_mod._unpack_raw_artifact(bad_zip_b64, "", "päss")

    # Valid ZIP containing no .xml file
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", b"hello")
    no_xml_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    with pytest.raises(ValueError, match="does not contain an XML"):
        aadhaar_mod._unpack_raw_artifact(no_xml_b64, "", None)
