from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
FALLBACK_SYNOPSIS = "Not available due to source API error"
TRANSLATION_PROMPT = (
    "Translate the following English movie/anime synopsis into natural Vietnamese. "
    "Keep character names and title-specific proper nouns unchanged. "
    "Return only the Vietnamese translation, without explanations.\n\n"
    "{text}"
)


@dataclass(frozen=True)
class TranslationResult:
    provider: str
    text: str


def load_environment() -> None:
    load_dotenv(ROOT / ".env")


def create_db_engine():
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def load_sample_titles(limit: int) -> list[dict]:
    engine = create_db_engine()
    sql = """
        SELECT title_id, primary_title, synopsis
        FROM dim_titles
        WHERE synopsis IS NOT NULL
          AND btrim(synopsis) <> ''
          AND synopsis <> :fallback_synopsis
        ORDER BY title_id
        LIMIT :limit
    """
    with engine.connect() as conn:
        rows = conn.execute(text(sql), {"fallback_synopsis": FALLBACK_SYNOPSIS, "limit": limit}).mappings().all()
    return [dict(row) for row in rows]


def _prompt(text_value: str) -> str:
    return TRANSLATION_PROMPT.format(text=text_value.strip())


def _translate_with_groq(text_value: str) -> str:
    from groq import Groq

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    client = Groq(api_key=api_key, timeout=30)
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    completion = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": _prompt(text_value)}],
        temperature=0.2,
        max_tokens=700,
    )
    return completion.choices[0].message.content.strip()


def _translate_with_gemini(text_value: str) -> str:
    import google.generativeai as genai

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    genai.configure(api_key=api_key)
    model_name = os.getenv("GEMINI_MODEL", "models/gemini-2.0-flash")
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(
        _prompt(text_value),
        generation_config={"temperature": 0.2, "max_output_tokens": 700},
        request_options={"timeout": 30},
    )
    return response.text.strip()


def _translate_with_openrouter(text_value: str) -> str:
    from openai import OpenAI

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")

    model = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-70b-instruct")
    client = OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        timeout=30,
        default_headers={
            "HTTP-Referer": "https://localhost/rec-sys",
            "X-Title": "HybridRec",
        },
    )
    completion = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": _prompt(text_value)}],
        temperature=0.2,
        max_tokens=700,
    )
    return completion.choices[0].message.content.strip()


def translate_synopsis(text_value: str) -> TranslationResult:
    providers = [
        ("Groq", _translate_with_groq),
        ("Gemini", _translate_with_gemini),
        ("OpenRouter", _translate_with_openrouter),
    ]
    errors: list[str] = []

    for provider, translate in providers:
        try:
            translated = translate(text_value)
            if translated:
                return TranslationResult(provider=provider, text=translated)
            errors.append(f"{provider}: empty response")
        except Exception as exc:
            errors.append(f"{provider}: {type(exc).__name__}: {exc}")
            print(f"[WARN] {provider} failed, falling back: {type(exc).__name__}: {exc}", flush=True)

    raise RuntimeError("All translation providers failed: " + " | ".join(errors))


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Translate sample title synopsis values")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    load_environment()
    titles = load_sample_titles(args.limit)
    if not titles:
        raise SystemExit("[ERROR] No valid English synopsis rows found in dim_titles")

    for index, title in enumerate(titles, 1):
        print(f"\n[{index}/{len(titles)}] title_id={title['title_id']} - {title['primary_title']}", flush=True)
        result = translate_synopsis(title["synopsis"])
        print(f"Provider: {result.provider}", flush=True)
        print(result.text, flush=True)


if __name__ == "__main__":
    main()
