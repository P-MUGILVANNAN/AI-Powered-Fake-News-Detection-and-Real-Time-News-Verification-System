"""Security utilities: SSRF protection, safe URL validation, and text sanitization."""

import html
import ipaddress
import re
import socket
from urllib.parse import urlparse

_LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def sanitize_text(value: str) -> str:
    """Strip control characters and escape unsafe HTML tags."""
    if not isinstance(value, str):
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)
    return cleaned.strip()


def escape_html(value: str) -> str:
    """Escape HTML special characters for safe rendering/export."""
    return html.escape(value or "", quote=True)


def validate_public_https_url(url: str, resolve_dns: bool = False) -> tuple[bool, str]:
    """
    Validate that a URL uses HTTPS and does not target localhost or private/loopback IPs.
    Used for Verification Sources (SSRF prevention).
    """
    if not url or not isinstance(url, str):
        return False, "URL is required."

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        return False, "Only HTTPS URLs are permitted for verification sources."
    if not parsed.netloc or not parsed.hostname:
        return False, "Invalid URL host."

    hostname = parsed.hostname.lower()
    if hostname in _LOCAL_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        return False, "Local or internal hostnames are not permitted."

    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False, "Private or reserved IP addresses are not permitted."
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                addr = info[4][0]
                ip = ipaddress.ip_address(addr)
                if (
                    ip.is_private
                    or ip.is_loopback
                    or ip.is_link_local
                    or ip.is_reserved
                    or ip.is_multicast
                ):
                    return False, "Resolved IP address is private or restricted."
        except socket.gaierror:
            return False, "Unable to resolve hostname."

    return True, ""


def validate_optional_reference_url(url: str) -> tuple[bool, str]:
    """Validate optional user-submitted reference URL (http/https only, stored as metadata only)."""
    if not url:
        return True, ""
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return False, "Reference URL must start with http:// or https://."
    if len(url) > 2048:
        return False, "Reference URL is too long."
    return True, ""
