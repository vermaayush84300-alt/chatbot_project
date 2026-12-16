import ipaddress
import socket
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.integrations.schemas.integration import RiskClassification


def validate_external_url(url: str) -> str:
    """Validate URL scheme and block localhost, private IPs, and cloud metadata endpoints (SSRF guard)."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are permitted.")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("URL must include a valid hostname.")
    if host in {"localhost", "127.0.0.1", "::1", "0.0.0.0", "metadata.google.internal"}:
        raise ValueError(f"SSRF protection blocked restricted host '{host}'.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"SSRF protection blocked private/reserved IP '{host}'.")
    except ValueError as exc:
        if "SSRF protection" in str(exc):
            raise
        # Hostname: resolve if possible without failing on offline test domains
        try:
            resolved = socket.gethostbyname(host)
            ip = ipaddress.ip_address(resolved)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise ValueError(f"SSRF protection blocked resolved private IP '{resolved}'.")
        except OSError:
            pass
    return url.strip()


@dataclass(frozen=True)
class OperationSpec:
    operation_id: str
    name: str
    description: str
    risk_level: RiskClassification
    requires_approval: bool = False
    allowed_agents: tuple[str, ...] = ()
    timeout_seconds: int = 15
    idempotent: bool = True


@dataclass
class ConnectorResult:
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    external_resource_id: str | None = None
    error: str | None = None
    unknown_outcome: bool = False


class BaseConnector(ABC):
    provider: str = "base"

    @abstractmethod
    def list_operations(self) -> list[OperationSpec]:
        """Return supported operations for this connector."""

    @abstractmethod
    def health_check(self, config: dict[str, Any], secret: str) -> tuple[bool, str]:
        """Verify connector configuration and credentials."""

    @abstractmethod
    def execute(
        self,
        operation_id: str,
        params: dict[str, Any],
        config: dict[str, Any],
        secret: str,
    ) -> ConnectorResult:
        """Execute a validated operation."""
