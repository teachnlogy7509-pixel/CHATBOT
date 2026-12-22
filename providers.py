"""Ordered failover for text and quiz requests. Images stay with Gemini."""
import json
import os
import httpx
from google import genai
from google.genai import types
from config import GEMINI_MODEL


def keys(name, primary=None):
    values = [primary or os.getenv(name)] + [os.getenv(f"{name}_{i}") for i in range(2, 6)]
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))


def create_gemini_client(api_key):
    return [genai.Client(api_key=k, http_options=types.HttpOptions(timeout=20000))
            for k in keys("GEMINI_API_KEY", api_key)]


def alternatives(prompt, schema):
    for name, url, default in (
        ("GROQ", "https://api.groq.com/openai/v1/chat/completions", "llama-3.3-70b-versatile"),
        ("OPENROUTER", "https://openrouter.ai/api/v1/chat/completions", "openrouter/free"),
    ):
        for key in keys(name + "_API_KEY"):
            body = {"model": os.getenv(name + "_MODEL") or default,
                    "messages": [{"role": "user", "content": prompt}]}
            if schema:
                body["messages"].insert(0, {"role": "system", "content":
                    "Return only a JSON object with all fields. Unused strings must be empty. Schema: "
                    + json.dumps(schema)})
            try:
                res = httpx.post(url, headers={"Authorization": "Bearer " + key},
                                 json=body, timeout=20)
                res.raise_for_status()
                yield res.json()["choices"][0]["message"]["content"]
            except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
                continue


def generate(clients, prompt, schema=None):
    def candidates():
        for client in clients:
            try:
                options = {}
                if schema:
                    options["config"] = types.GenerateContentConfig(
                        response_mime_type="application/json", response_schema=schema)
                yield client.models.generate_content(model=GEMINI_MODEL, contents=prompt, **options).text
            except Exception:
                continue
        if isinstance(prompt, str):
            yield from alternatives(prompt, schema)

    for raw in candidates():
        if not isinstance(raw, str) or not raw.strip():
            continue
        if not schema:
            return raw.strip()
        try:
            data = json.loads(raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```"))
            opts = data["options"]
            if (isinstance(opts, list) and len(opts) == 4 and
                    all(isinstance(o, str) and o.strip() for o in opts) and
                    type(data["correct_option"]) is int and data["correct_option"] in range(4)
                    and all(isinstance(data[k], str) for k in ("question","assertion","reason","explanation"))):
                return data
        except (ValueError, KeyError, TypeError):
            continue
    raise RuntimeError("AI अभी उपलब्ध नहीं है। थोड़ी देर बाद कोशिश करें।")
