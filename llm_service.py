"""LLM service abstraction for invoice image parsing."""

import base64
import os
from abc import ABC, abstractmethod
from pathlib import Path

SCHEMA_DIR = Path(__file__).parent / "schema"
XSD_PATH = SCHEMA_DIR / "isdoc-invoice-6.0.2.xsd"
SCH_PATH = SCHEMA_DIR / "isdoc-6.0.2.sch"
EXAMPLE_PATH = SCHEMA_DIR / "isdoc-example.xml"
PROMPT_PATH = SCHEMA_DIR / "system_prompt.md"
REPAIR_PROMPT_PATH = SCHEMA_DIR / "repair_prompt.md"

# Load the full XSD, SCH, example and prompt templates at module level
_xsd_content = XSD_PATH.read_text(encoding="utf-8")
_sch_content = SCH_PATH.read_text(encoding="utf-8")
_example_content = EXAMPLE_PATH.read_text(encoding="utf-8")

SYSTEM_PROMPT = (PROMPT_PATH.read_text(encoding="utf-8")
    .replace("{example}", _example_content)
    .replace("{xsd}", _xsd_content)
    .replace("{sch}", _sch_content)
)

REPAIR_PROMPT_TEMPLATE = REPAIR_PROMPT_PATH.read_text(encoding="utf-8")


def _format_repair_prompt(errors: str, xml: str) -> str:
    return REPAIR_PROMPT_TEMPLATE.replace("{errors}", errors).replace("{xml}", xml)


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def parse_invoice_image(self, image_data: bytes, mime_type: str) -> str:
        """Send invoice image to LLM and get ISDOC XML back."""
        ...

    @abstractmethod
    async def repair_xml(self, xml: str, errors: str) -> str:
        """Send XML with errors back to LLM for repair."""
        ...


class GeminiProvider(LLMProvider):
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY", "")
        self.model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

    async def parse_invoice_image(self, image_data: bytes, mime_type: str) -> str:
        import httpx
        b64 = base64.b64encode(image_data).decode()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [
                {"inline_data": {"mime_type": mime_type, "data": b64}},
                {"text": "Parse this Czech invoice image and produce a valid ISDOC 6.0.2 XML document. Follow the XSD schema exactly."}
            ]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 65536}
        }
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    async def repair_xml(self, xml: str, errors: str) -> str:
        import httpx
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [
                {"text": _format_repair_prompt(errors=errors, xml=xml)}
            ]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 65536}
        }
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]


class OpenAIProvider(LLMProvider):
    def __init__(self):
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.model = os.environ.get("OPENAI_MODEL", "gpt-4o")

    async def _call(self, messages: list) -> str:
        import httpx
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {"model": self.model, "messages": messages, "temperature": 0.1, "max_tokens": 65536}
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    async def parse_invoice_image(self, image_data: bytes, mime_type: str) -> str:
        b64 = base64.b64encode(image_data).decode()
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                {"type": "text", "text": "Parse this Czech invoice image and produce a valid ISDOC 6.0.2 XML document. Follow the XSD schema exactly."}
            ]}
        ]
        return await self._call(messages)

    async def repair_xml(self, xml: str, errors: str) -> str:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _format_repair_prompt(errors=errors, xml=xml)}
        ]
        return await self._call(messages)


class ClaudeProvider(LLMProvider):
    def __init__(self):
        self.api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        self.model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

    async def _call(self, messages: list) -> str:
        import httpx
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {"model": self.model, "max_tokens": 65536, "temperature": 0.1,
                   "system": SYSTEM_PROMPT, "messages": messages}
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]

    async def parse_invoice_image(self, image_data: bytes, mime_type: str) -> str:
        b64 = base64.b64encode(image_data).decode()
        messages = [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": mime_type, "data": b64}},
            {"type": "text", "text": "Parse this Czech invoice image and produce a valid ISDOC 6.0.2 XML document. Follow the XSD schema exactly."}
        ]}]
        return await self._call(messages)

    async def repair_xml(self, xml: str, errors: str) -> str:
        messages = [{"role": "user", "content": _format_repair_prompt(errors=errors, xml=xml)}]
        return await self._call(messages)


def get_provider(name: str) -> LLMProvider:
    providers = {
        "gemini": GeminiProvider,
        "openai": OpenAIProvider,
        "claude": ClaudeProvider,
    }
    if name not in providers:
        raise ValueError(f"Unknown provider: {name}. Choose from: {list(providers.keys())}")
    return providers[name]()

