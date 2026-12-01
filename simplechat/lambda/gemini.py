"""Gemini の API 形式をチャットアプリの会話形式に接続する。"""

import json
import re
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


class GeminiError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


@lru_cache(maxsize=1)
def _api_key(secret_arn):
    client = boto3.client("secretsmanager", config=Config(
        connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 1},
    ))
    try:
        value = client.get_secret_value(SecretId=secret_arn).get("SecretString")
    except (BotoCoreError, ClientError):
        raise GeminiError("secret", "Gemini のシークレットを読み出せません") from None
    if not value or not value.strip():
        raise GeminiError("secret", "Gemini のシークレットにキーがありません")
    return value.strip()


def generate_gemini(model, secret_arn, messages):
    if not re.fullmatch(r"gemini-[a-z0-9.-]+", model):
        raise GeminiError("model", "Gemini のモデル ID を確認してください")

    payload = {
        "contents": [
            {"role": "model" if message["role"] == "assistant" else "user",
             "parts": [{"text": message["content"]}]}
            for message in messages
        ],
        "generationConfig": {"maxOutputTokens": 512},
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": _api_key(secret_arn)},
        method="POST",
    )
    try:
        with urlopen(request, timeout=18) as response:
            result = json.load(response)
    except HTTPError as error:
        kind = "quota" if error.code == 429 else "http"
        # エラー本文やリクエストヘッダーをログに残さない。
        raise GeminiError(kind, f"Gemini API HTTP {error.code}") from None
    except TimeoutError:
        raise GeminiError("timeout", "Gemini API が時間内に応答しませんでした") from None
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise GeminiError("timeout", "Gemini API が時間内に応答しませんでした") from None
        raise GeminiError("connection", "Gemini API へ接続できません") from None
    except (ValueError, UnicodeError):
        raise GeminiError("response", "Gemini API が不正な JSON を返しました") from None

    try:
        candidate = result["candidates"][0]
        text = "".join(
            part["text"] for part in candidate["content"]["parts"]
            if isinstance(part.get("text"), str) and not part.get("thought")
        )
    except (KeyError, IndexError, TypeError, AttributeError):
        text = ""
    if not text.strip():
        raise GeminiError("response", "Gemini API に回答本文がありません")
    print("Gemini response:", json.dumps({
        "finish_reason": candidate.get("finishReason"),
        "usage": result.get("usageMetadata"),
    }))
    return text
