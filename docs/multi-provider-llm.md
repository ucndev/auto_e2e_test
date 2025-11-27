# マルチプロバイダーLLM対応

本システムはOpenAIとGoogle Geminiの両方のLLMプロバイダーに対応しています。

## 対応プロバイダーとモデル

### OpenAI
- gpt-5.1（デフォルト）
- gpt-4o
- gpt-4o-mini
- gpt-4-turbo
- gpt-4
- gpt-3.5-turbo

### Google Gemini
- gemini-3-pro-preview（最新の推論モデル）
- gemini-2.5-pro
- gemini-2.5-flash
- gemini-1.5-pro
- gemini-1.5-flash

## 環境変数設定

`.env`ファイルに以下を設定してください：

```bash
# OpenAI設定
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-5.1

# Google Gemini設定
GOOGLE_API_KEY=your-google-api-key

# デフォルトLLMモデル（プロバイダーはモデル名から自動判定）
LLM_MODEL=gpt-5.1
```

## 使用方法

### LLMクライアント

```python
from src.llm.client import LLMClient, get_available_models

# OpenAIモデルを使用（デフォルト）
client = LLMClient()
result = client.generate_completion("こんにちは")

# 明示的にGeminiモデルを指定
client = LLMClient(model="gemini-3-pro-preview")
result = client.generate_completion("こんにちは")

# 利用可能なモデル一覧を取得
models = get_available_models()
# {'openai': ['gpt-5.1', ...], 'gemini': ['gemini-3-pro-preview', ...]}
```

### ブラウザ操作エージェント（browser-use）

```python
from src.browser_agent.agent import SiteMonitorAgent, TaskType

# OpenAIモデルで実行
agent = SiteMonitorAgent(model="gpt-4o")
result = agent.run_sync(
    url="https://example.com",
    site_name="Example",
    task_type=TaskType.EXPLORE,
)

# Geminiモデルで実行
agent = SiteMonitorAgent(model="gemini-2.5-flash")
result = agent.run_sync(
    url="https://example.com",
    site_name="Example",
    task_type=TaskType.MONITOR,
)

# 利用可能なモデル一覧
models = SiteMonitorAgent.get_available_models()
```

## プロバイダー自動判定

モデル名に基づいてプロバイダーが自動判定されます：
- `gemini-`で始まるモデル -> Google Gemini
- その他 -> OpenAI

```python
from src.llm.client import get_provider_from_model, LLMProvider

provider = get_provider_from_model("gemini-3-pro-preview")
# LLMProvider.GEMINI

provider = get_provider_from_model("gpt-5.1")
# LLMProvider.OPENAI
```

## 機能対応表

| 機能 | OpenAI | Gemini |
|------|--------|--------|
| テキスト生成 | 対応 | 対応 |
| Vision（画像入力） | 対応 | 対応 |
| Function Calling（ツール使用） | 対応 | 対応 |
| ストリーミング | 対応 | 対応 |
| browser-use連携 | 対応 | 対応 |

## Gemini 3の特徴

Gemini 3は2025年11月にリリースされたGoogleの最新モデルです：

- 100万トークンのコンテキストウィンドウ
- 高度なエージェント機能
- マルチモーダル対応（テキスト、画像、動画）
- Thought Signatures（思考署名）による推論の一貫性維持

### 推奨設定

```python
# 高速な応答が必要な場合
client = LLMClient(model="gemini-2.5-flash")

# 高精度な推論が必要な場合
client = LLMClient(model="gemini-3-pro-preview")
```

## 依存パッケージ

```
langchain-google-genai>=3.1.0
google-genai>=1.51.0
```

## 参考資料

- [Gemini 3 Developer Guide](https://ai.google.dev/gemini-api/docs/gemini-3)
- [LangChain Google GenAI](https://python.langchain.com/docs/integrations/chat/google_generative_ai/)
- [Google GenAI SDK](https://googleapis.github.io/python-genai/)
