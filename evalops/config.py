import json
import os
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///evalops.db"))
    api_keys: dict[str, str] = field(default_factory=lambda: json.loads(os.getenv("EVALOPS_API_KEYS", "{}")))
    metrics_key: str = field(default_factory=lambda: os.getenv("EVALOPS_METRICS_KEY", ""))
    max_body_bytes: int = field(default_factory=lambda: int(os.getenv("EVALOPS_MAX_BODY_BYTES", str(5*1024*1024))))
    lease_seconds: int = field(default_factory=lambda: int(os.getenv("EVALOPS_LEASE_SECONDS", "120")))
    max_attempts: int = field(default_factory=lambda: int(os.getenv("EVALOPS_MAX_ATTEMPTS", "3")))
    poll_seconds: float = field(default_factory=lambda: float(os.getenv("EVALOPS_POLL_SECONDS", "1")))

    def __post_init__(self):
        if not isinstance(self.api_keys, dict) or any(not isinstance(k, str) or len(k) < 16 or not isinstance(v, str) or not v or len(v)>100 for k,v in self.api_keys.items()):
            raise ValueError("EVALOPS_API_KEYS must map keys (>=16 chars) to tenant identifiers (1-100 chars)")
        if self.metrics_key and (len(self.metrics_key)<16 or self.metrics_key in self.api_keys):
            raise ValueError("Metrics key must be separate and at least 16 characters")
        if not 1024 <= self.max_body_bytes <= 50*1024*1024:
            raise ValueError("Invalid maximum body size")
        if self.lease_seconds < 2 or not 1 <= self.max_attempts <= 20 or self.poll_seconds <= 0:
            raise ValueError("Invalid worker settings")
