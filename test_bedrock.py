"""Check Bedrock configuration without network access unless --live is passed."""

import argparse
import os
import sys

DEFAULT_BASE_URL = "https://bedrock-mantle.eu-north-1.api.aws/v1"
DEFAULT_MODEL = "openai.gpt-oss-120b"


def read_settings(environ):
    """Use the same environment variable names and defaults as app.py."""
    api_key = environ.get("OPENAI_API_KEY", "").strip()
    base_url = environ.get("OPENAI_BASE_URL", "").strip() or DEFAULT_BASE_URL
    model_id = environ.get("BEDROCK_MODEL_ID", "").strip() or DEFAULT_MODEL
    if not api_key:
        raise ValueError("OPENAI_API_KEY is missing. Configure it locally.")
    if not base_url.startswith("https://"):
        raise ValueError("OPENAI_BASE_URL must be an HTTPS endpoint.")
    return api_key, base_url, model_id


def run_check(environ, *, live=False, client_factory=None, output=print):
    """Return a process exit code; never expose API keys or provider payloads."""
    try:
        api_key, base_url, model_id = read_settings(environ)
    except ValueError as error:
        output(str(error))
        return 2

    if not live:
        output("Configuration is present. No API request was made.")
        output("Use --live only after verifying model access and usage costs.")
        return 0

    try:
        if client_factory is None:
            from openai import OpenAI
            client_factory = OpenAI

        client = client_factory(
            api_key=api_key,
            base_url=base_url,
            timeout=30.0,
            max_retries=0,
        )
        response = client.chat.completions.create(
            model=model_id,
            messages=[{"role": "user", "content": "Explain machine learning in two simple sentences."}],
            max_tokens=150,
        )
        answer = (response.choices[0].message.content or "").strip()
        if not answer:
            output("The model returned no text.")
            return 1
        output("SUCCESS: the model returned text.")
        return 0
    except Exception as error:
        # Provider exceptions may contain sensitive headers or response text.
        output("Live check failed: " + type(error).__name__)
        status = getattr(error, "status_code", None)
        if isinstance(status, int):
            output(f"HTTP status: {status}")
        return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Make one real Bedrock API call; usage costs may apply.",
    )
    args = parser.parse_args(argv)

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        print("Install dependencies with python -m pip install -r requirements.txt.")
        return 2

    return run_check(os.environ, live=args.live)


if __name__ == "__main__":
    sys.exit(main())
