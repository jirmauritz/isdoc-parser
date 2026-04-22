# ISDOC Parser

A web application that converts Czech invoice images into valid [ISDOC 6.0.2](https://isdoc.cz/) XML documents using LLMs. Upload an invoice image, and the app will extract all data and produce a standards-compliant ISDOC file — with automatic validation and self-repair.

## How It Works

1. Upload an invoice image (PNG, JPEG, etc.) via the web UI.
2. The selected LLM extracts invoice data and generates ISDOC 6.0.2 XML.
3. The XML is validated against the official XSD schema.
4. If validation fails, the LLM attempts to fix errors automatically (up to 3 attempts).
5. Download the resulting `.isdoc` file.

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

## Setup & Run

```bash
# Install dependencies
uv sync

# Set required environment variables (see below)
export LLM_PROVIDER=gemini
export GEMINI_API_KEY=your-api-key

# Start the server
uv run uvicorn main:app --reload
```

Then open http://localhost:8000 in your browser.

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `LLM_PROVIDER` | No | `gemini` | LLM provider to use: `gemini`, `openai`, or `claude` |
| `GEMINI_API_KEY` | If using Gemini | — | Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Gemini model name |
| `OPENAI_API_KEY` | If using OpenAI | — | OpenAI API key |
| `OPENAI_MODEL` | No | `gpt-4o` | OpenAI model name |
| `ANTHROPIC_API_KEY` | If using Claude | — | Anthropic API key |
| `ANTHROPIC_MODEL` | No | `claude-sonnet-4-20250514` | Anthropic model name |

## License

See [LICENSE](LICENSE).

