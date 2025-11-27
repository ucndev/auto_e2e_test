import pytest
import os
from src.llm.client import (
    LLMClient,
    LLMProvider,
    get_provider_from_model,
    get_available_models,
    AVAILABLE_MODELS,
)
from src.llm.test_generator import PlaywrightTestGenerator
from src.storage.db import init_db


@pytest.fixture(scope="module")
def setup_env():
    """環境変数のセットアップ"""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    init_db()
    yield


@pytest.fixture(scope="module")
def setup_gemini_env():
    """Gemini環境変数のセットアップ"""
    if not os.getenv("GOOGLE_API_KEY"):
        pytest.skip("GOOGLE_API_KEY not set")
    yield


class TestProviderDetection:
    """プロバイダー判定のテスト"""

    def test_get_provider_from_openai_model(self):
        """OpenAIモデルからプロバイダーを判定"""
        assert get_provider_from_model("gpt-5.1") == LLMProvider.OPENAI
        assert get_provider_from_model("gpt-4o") == LLMProvider.OPENAI
        assert get_provider_from_model("gpt-4o-mini") == LLMProvider.OPENAI
        assert get_provider_from_model("gpt-4-turbo") == LLMProvider.OPENAI

    def test_get_provider_from_gemini_model(self):
        """Geminiモデルからプロバイダーを判定"""
        assert get_provider_from_model("gemini-3-pro-preview") == LLMProvider.GEMINI
        assert get_provider_from_model("gemini-2.5-pro") == LLMProvider.GEMINI
        assert get_provider_from_model("gemini-2.5-flash") == LLMProvider.GEMINI
        assert get_provider_from_model("gemini-1.5-pro") == LLMProvider.GEMINI

    def test_get_available_models(self):
        """利用可能なモデル一覧を取得"""
        models = get_available_models()
        assert "openai" in models
        assert "gemini" in models
        assert "gpt-5.1" in models["openai"]
        assert "gemini-3-pro-preview" in models["gemini"]

    def test_available_models_constant(self):
        """AVAILABLE_MODELS定数の内容確認"""
        assert LLMProvider.OPENAI in AVAILABLE_MODELS
        assert LLMProvider.GEMINI in AVAILABLE_MODELS
        assert len(AVAILABLE_MODELS[LLMProvider.OPENAI]) >= 3
        assert len(AVAILABLE_MODELS[LLMProvider.GEMINI]) >= 3


class TestOpenAIClient:
    """OpenAIクライアントのテスト"""

    def test_llm_client_initialization(self, setup_env):
        """LLMクライアントの初期化テスト"""
        client = LLMClient()
        assert client.provider == LLMProvider.OPENAI
        assert client.api_key is not None

    def test_llm_client_explicit_model(self, setup_env):
        """明示的にモデルを指定した初期化"""
        client = LLMClient(model="gpt-4o")
        assert client.model == "gpt-4o"
        assert client.provider == LLMProvider.OPENAI


def test_llm_client_generate_completion(setup_env):
    """LLMでのテキスト生成テスト"""
    client = LLMClient()
    result = client.generate_completion(
        prompt="こんにちは。元気ですか？",
        temperature=0.5,
        max_tokens=100,
    )
    assert isinstance(result, str)
    assert len(result) > 0
    print(f"\nLLM応答: {result}")


def test_playwright_test_generator(setup_env):
    """Playwrightテスト生成のテスト"""
    generator = PlaywrightTestGenerator()

    result = generator.generate_test(
        target_url="https://example.com",
        error_message="ページが表示されない",
        layer="business",
    )

    assert "test_name" in result
    assert "test_file_path" in result
    assert "test_code" in result
    assert "db_record_id" in result

    # 生成されたコードの検証
    assert "from playwright.sync_api import sync_playwright" in result["test_code"]
    assert "def test_generated_" in result["test_code"]

    print(f"\nテスト名: {result['test_name']}")
    print(f"ファイルパス: {result['test_file_path']}")
    print(f"生成されたコード:\n{result['test_code']}")


class TestGeminiClient:
    """Geminiクライアントのテスト"""

    def test_gemini_client_initialization(self, setup_gemini_env):
        """Geminiクライアントの初期化テスト"""
        client = LLMClient(model="gemini-2.5-flash")
        assert client.model == "gemini-2.5-flash"
        assert client.provider == LLMProvider.GEMINI
        assert client._gemini_client is not None
        print(f"\nGeminiクライアント初期化成功: model={client.model}")

    def test_gemini_generate_completion(self, setup_gemini_env):
        """GeminiでのテキストPython生成テスト"""
        client = LLMClient(model="gemini-2.5-flash")
        result = client.generate_completion(
            prompt="Pythonでフィボナッチ数列を生成する関数を簡潔に書いてください",
            temperature=0.5,
            max_tokens=200,
        )
        assert isinstance(result, str)
        assert len(result) > 0
        print(f"\nGemini応答:\n{result}")

    def test_gemini_3_model_initialization(self, setup_gemini_env):
        """Gemini 3モデルの初期化テスト"""
        client = LLMClient(model="gemini-3-pro-preview")
        assert client.model == "gemini-3-pro-preview"
        assert client.provider == LLMProvider.GEMINI
        print(f"\nGemini 3クライアント初期化成功: model={client.model}")


class TestBrowserAgentModels:
    """BrowserAgentのモデル選択テスト"""

    def test_browser_agent_available_models(self):
        """BrowserAgentで利用可能なモデル一覧取得"""
        from src.browser_agent.agent import SiteMonitorAgent

        models = SiteMonitorAgent.get_available_models()
        assert "openai" in models
        assert "gemini" in models
        assert len(models["openai"]) >= 3
        assert len(models["gemini"]) >= 3
        print(f"\n利用可能なモデル: {models}")

    def test_browser_agent_openai_model(self, setup_env):
        """BrowserAgentのOpenAIモデル設定"""
        from src.browser_agent.agent import SiteMonitorAgent

        agent = SiteMonitorAgent(model="gpt-4o")
        assert agent.model == "gpt-4o"
        assert agent.provider == LLMProvider.OPENAI

    def test_browser_agent_gemini_model(self, setup_gemini_env):
        """BrowserAgentのGeminiモデル設定"""
        from src.browser_agent.agent import SiteMonitorAgent

        agent = SiteMonitorAgent(model="gemini-2.5-flash")
        assert agent.model == "gemini-2.5-flash"
        assert agent.provider == LLMProvider.GEMINI
