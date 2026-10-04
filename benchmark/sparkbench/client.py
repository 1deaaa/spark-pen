"""OpenAI 兼容推理客户端（面向 llama-server /v1/chat/completions）。

约定：服务端以 --jinja 使用模型自带 chat template；--reasoning-format none
保证 <think>...</think> 原样保留在 content 中，由 validators 统一剥离。
"""

from __future__ import annotations

import time

import requests
from .measurement import q8_decoding


class ChatClient:
    def __init__(self, endpoint: str, model_name: str, api_key: str = "none",
                 temperature: float = 0.6, top_p: float = 0.95,
                 max_tokens: int = 12288, timeout: int = 1800,
                 top_k: int = 40, min_p: float = 0.05):
        self.url = endpoint.rstrip("/") + "/chat/completions"
        self.model_name = model_name
        self.api_key = api_key
        self.temperature = temperature
        self.top_p = top_p
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.decoding = q8_decoding(temperature, top_p, top_k, min_p)

    def chat(self, messages: list[dict], seed: int | None = None, retries: int = 3) -> dict:
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": self.max_tokens,
            "stream": False,
            **self.decoding,
        }
        if seed is not None:
            payload["seed"] = seed
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        last_err = None
        for attempt in range(retries):
            try:
                t0 = time.time()
                resp = requests.post(self.url, json=payload, headers=headers, timeout=self.timeout)
                resp.raise_for_status()
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                return {
                    "content": choice.get("message", {}).get("content") or "",
                    "finish_reason": choice.get("finish_reason"),
                    "usage": data.get("usage") or {},
                    "wall_time_s": round(time.time() - t0, 2),
                }
            except Exception as e:  # noqa: BLE001 — 网络层统一重试
                last_err = e
                time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"chat 请求失败（重试 {retries} 次）: {last_err}")
