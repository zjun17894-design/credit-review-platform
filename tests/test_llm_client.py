"""测试 LLM 客户端"""
import pytest
from unittest.mock import patch, MagicMock
from src.credit_review.llm.client import LLMClient


class TestLLMClient:
    def test_init_with_defaults(self):
        """传入 api_key，验证 model 默认 deepseek-chat, temperature 0.3"""
        client = LLMClient(api_key="test-key")
        assert client.model == "deepseek-chat"
        assert client.temperature == 0.3
        assert client.max_tokens == 2048
        assert client.api_key == "test-key"

    def test_init_from_config(self):
        """从配置 dict 创建客户端"""
        config = {
            "model": "deepseek-reasoner",
            "temperature": 0.5,
            "max_tokens": 4096,
        }
        client = LLMClient.from_config(config, api_key="config-key")
        assert client.model == "deepseek-reasoner"
        assert client.temperature == 0.5
        assert client.max_tokens == 4096
        assert client.api_key == "config-key"

    @patch("src.credit_review.llm.client.OpenAI")
    def test_chat_success(self, mock_openai):
        """mock 返回"分析结果"，验证 client.chat 返回该文本"""
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "分析结果"
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create.return_value = mock_response

        client = LLMClient(api_key="test-key")
        result = client.chat([{"role": "user", "content": "分析"}])
        assert result == "分析结果"
        mock_instance.chat.completions.create.assert_called_once()

    @patch("src.credit_review.llm.client.OpenAI")
    def test_chat_with_retry_success(self, mock_openai):
        """第一次抛异常，第二次成功，验证返回"重试成功" """
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "重试成功"
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create.side_effect = [
            Exception("API 错误"),
            mock_response,
        ]

        client = LLMClient(api_key="test-key")
        result = client.chat([{"role": "user", "content": "分析"}], max_retries=2)
        assert result == "重试成功"
        assert mock_instance.chat.completions.create.call_count == 2

    @patch("src.credit_review.llm.client.OpenAI")
    def test_chat_all_retries_fail(self, mock_openai):
        """每次调用都异常，验证返回 None（降级）"""
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create.side_effect = Exception("持续错误")

        client = LLMClient(api_key="test-key")
        result = client.chat([{"role": "user", "content": "分析"}], max_retries=2)
        assert result is None
        assert mock_instance.chat.completions.create.call_count == 3  # 初始 + 2 次重试

    @patch("src.credit_review.llm.client.OpenAI")
    def test_chat_with_custom_params(self, mock_openai):
        """验证可以传入自定义 temperature 和 max_tokens 覆盖默认值"""
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "自定义参数"
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create.return_value = mock_response

        client = LLMClient(api_key="test-key", temperature=0.1, max_tokens=512)
        result = client.chat(
            [{"role": "user", "content": "hello"}],
            temperature=0.7,
            max_tokens=1024,
        )
        assert result == "自定义参数"
        _, kwargs = mock_instance.chat.completions.create.call_args
        assert kwargs["temperature"] == 0.7
        assert kwargs["max_tokens"] == 1024
