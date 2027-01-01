"""Aadhaar PII masking logging filter and text redaction utilities.

In compliance with the Digital Personal Data Protection Act, 2023 (DPDP Act)
and UIDAI guidelines, 12-digit Aadhaar sequences must be masked to only show
the last 4 digits across logs, exception messages, reprs, and tool outputs.
"""

from __future__ import annotations

import logging
import re

# Match 12-digit formatted numbers grouped as 4-4-4 with spaces, hyphens, dots, or slashes
_AADHAAR_FORMATTED_RE = re.compile(r"(?<!\d)(\d{4})[-\s._/]+(\d{4})[-\s._/]+(\d{4})(?!\d)")

# Match space/hyphen grouped digits (12+ digits total, e.g. "2959 45837260")
_GROUPED_DIGITS_RE = re.compile(r"(?<![\d:-])\d+(?:[ \-]+\d+)+(?![\d:-])")
_ISO_DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}(?:\s|$)")

# Match continuous runs of 12 or more digits: 123456789012
_RUN_12_DIGITS_RE = re.compile(r"\b\d{8,}(\d{4})\b")

# Match any un-word-bounded sequence of 12 consecutive digits
_RAW_12_CONSECUTIVE_RE = re.compile(r"\d{8,}(\d{4})")


def mask_aadhaar_text(text: str) -> str:
    """Redact 12-digit Aadhaar sequences to last 4 digits (e.g. 'XXXX XXXX 7261').

    Args:
        text: Any string potentially containing Aadhaar numbers or 12-digit runs.

    Returns:
        Redacted string with all 12-digit numbers masked to last 4 digits.
    """
    if not isinstance(text, str):
        text = str(text)

    # 1. Replace 12-digit grouped as 4-4-4 (spaces, hyphens, dots, underscores, slashes)
    def _rep_formatted(m: re.Match[str]) -> str:
        return f"XXXX XXXX {m.group(3)}"

    redacted = _AADHAAR_FORMATTED_RE.sub(_rep_formatted, text)

    # 2. Replace uneven space/hyphen groupings totaling 12+ digits (excluding ISO date prefixes)
    def _rep_grouped(m: re.Match[str]) -> str:
        matched = m.group(0)
        if _ISO_DATE_PREFIX_RE.match(matched):
            return matched
        digits = re.sub(r"\D", "", matched)
        if len(digits) >= 12:
            return f"XXXX XXXX {digits[-4:]}"
        return matched

    redacted = _GROUPED_DIGITS_RE.sub(_rep_grouped, redacted)

    # 3. Replace any continuous 12+ digit sequence
    def _rep_run(m: re.Match[str]) -> str:
        s = m.group(0)
        return "X" * (len(s) - 4) + m.group(1)

    redacted = _RUN_12_DIGITS_RE.sub(_rep_run, redacted)

    # 4. Defensive pass for any remaining 12-digit run without word boundary
    redacted = _RAW_12_CONSECUTIVE_RE.sub(_rep_run, redacted)

    return redacted


class AadhaarMaskingFilter(logging.Filter):
    """Logging filter that redacts 12-digit sequences and Aadhaar PII from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Filter and redact log records before output."""
        try:
            has_non_str_arg = False
            if record.args:
                arg_vals = (
                    list(record.args.values())
                    if isinstance(record.args, dict)
                    else list(record.args)
                )
                has_non_str_arg = any(not isinstance(a, str) for a in arg_vals)

            if not isinstance(record.msg, str) or has_non_str_arg:
                try:
                    rendered = record.getMessage()
                    record.msg = mask_aadhaar_text(rendered)
                    record.args = None
                except Exception:
                    record.msg = mask_aadhaar_text(str(record.msg))
                    if isinstance(record.args, dict):
                        record.args = {k: mask_aadhaar_text(str(v)) for k, v in record.args.items()}
                    elif isinstance(record.args, tuple):
                        record.args = tuple(mask_aadhaar_text(str(a)) for a in record.args)
            else:
                record.msg = mask_aadhaar_text(record.msg)
                if record.args:
                    if isinstance(record.args, dict):
                        record.args = {k: mask_aadhaar_text(str(v)) for k, v in record.args.items()}
                    elif isinstance(record.args, tuple):
                        record.args = tuple(mask_aadhaar_text(str(a)) for a in record.args)

            if record.exc_info:
                import traceback

                tb_str = "".join(traceback.format_exception(*record.exc_info))
                record.exc_text = mask_aadhaar_text(tb_str)
                record.exc_info = None
            elif record.exc_text:
                record.exc_text = mask_aadhaar_text(record.exc_text)

        except Exception:
            pass
        return True


def install_aadhaar_masking_filter(logger: logging.Logger | None = None) -> AadhaarMaskingFilter:
    """Install the AadhaarMaskingFilter on a logger (or root logger if None).

    Attaches to both the logger and all existing handlers.
    """
    flt = AadhaarMaskingFilter()
    target = logger or logging.getLogger()

    if not any(isinstance(f, AadhaarMaskingFilter) for f in target.filters):
        target.addFilter(flt)

    for h in target.handlers:
        if not any(isinstance(f, AadhaarMaskingFilter) for f in h.filters):
            h.addFilter(flt)

    # Also attach to 'mcp_india_stack' logger hierarchy
    pkg_logger = logging.getLogger("mcp_india_stack")
    if not any(isinstance(f, AadhaarMaskingFilter) for f in pkg_logger.filters):
        pkg_logger.addFilter(flt)

    return flt


# Install automatically on import
install_aadhaar_masking_filter()
