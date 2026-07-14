"""DeepSeek API 调用封装，支持重试和降级"""
import os
import random
import time
from openai import OpenAI


class LLMClient:
    """DeepSeek API 调用封装，支持重试和降级"""

    def __init__(self, api_key=None, base_url=None, model="deepseek-chat",
                 temperature=0.3, max_tokens=2048):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        self.base_url = base_url or os.getenv("DEEPSEEK_BASE_URL")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        client_kwargs = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url

        self._client = OpenAI(**client_kwargs)

    @classmethod
    def from_config(cls, config: dict, api_key=None):
        """从 YAML 配置创建客户端"""
        model = config.get("model", "deepseek-chat")
        temperature = config.get("temperature", 0.3)
        max_tokens = config.get("max_tokens", 2048)
        base_url = config.get("base_url")
        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def chat(self, messages, temperature=None, max_tokens=None, max_retries=3):
        """调用 LLM，内部使用 openai.OpenAI。失败重试（指数退避+抖动），全部失败返回 None"""
        temp = temperature if temperature is not None else self.temperature
        tokens = max_tokens if max_tokens is not None else self.max_tokens

        for attempt in range(max_retries + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temp,
                    max_tokens=tokens,
                )
                return response.choices[0].message.content
            except Exception:
                if attempt == max_retries:
                    return None
                wait = min(0.5 * (2 ** attempt) + random.uniform(0, 0.5), 30)
                time.sleep(wait)
