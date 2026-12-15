import json
import os
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass
class Chat:
    model: str
    endpoint: str = "http://localhost:11434/v1"
    input_rate: float = 0
    output_rate: float = 0

    def __post_init__(self):
        import math

        address = urlsplit(self.endpoint)
        if not address.hostname or (
            address.scheme != "https"
            and not (
                address.scheme == "http"
                and address.hostname in {"localhost", "127.0.0.1", "::1"}
            )
        ):
            raise ValueError("Use HTTPS or loopback HTTP")
        if not all(
            math.isfinite(x) and x >= 0 for x in (self.input_rate, self.output_rate)
        ):
            raise ValueError("invalid USD per million")

    def price(self, inputs, outputs):
        return (inputs * self.input_rate + outputs * self.output_rate) / 1e6

    def __call__(self, messages, limit, timeout):
        body = json.dumps(
            dict(
                model=self.model,
                messages=messages,
                max_tokens=limit,
                temperature=0,
                response_format={"type": "json_object"},
            )
        ).encode()
        headers = {"Content-Type": "application/json"}
        req = urllib.request.Request(
            self.endpoint.rstrip("/") + "/chat/completions", body, headers
        )
        if key := os.getenv("AGENTLAB_API_KEY"):
            req.add_unredirected_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read(1048576))
        usage = result["usage"]
        if any(
            type(usage[k]) is not int or usage[k] < 0
            for k in ("prompt_tokens", "completion_tokens")
        ):
            raise ValueError("invalid usage")
        return (
            result["choices"][0]["message"]["content"],
            usage["prompt_tokens"],
            usage["completion_tokens"],
        )
