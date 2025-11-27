import os
import json
import base64
from typing import Optional, Dict, Any, List, Union, Callable, Generator
from enum import Enum
from openai import OpenAI
from dotenv import load_dotenv
from dataclasses import dataclass, field

load_dotenv()


class LLMProvider(str, Enum):
    """LLMプロバイダー"""
    OPENAI = "openai"
    GEMINI = "gemini"


# 利用可能なモデル一覧（推奨順）
AVAILABLE_MODELS = {
    LLMProvider.OPENAI: [
        "gpt-5.1",  # デフォルト推奨
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-4",
        "gpt-3.5-turbo",
    ],
    LLMProvider.GEMINI: [
        "gemini-3-pro-preview",  # デフォルト推奨
        "gemini-2.5-pro",
        "gemini-2.5-flash",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
    ],
}

# デフォルトモデル
DEFAULT_OPENAI_MODEL = "gpt-5.1"
DEFAULT_GEMINI_MODEL = "gemini-3-pro-preview"


def get_provider_from_model(model: str) -> LLMProvider:
    """モデル名からプロバイダーを判定"""
    if model.startswith("gemini"):
        return LLMProvider.GEMINI
    return LLMProvider.OPENAI


def get_available_models() -> Dict[str, List[str]]:
    """利用可能なモデル一覧を取得"""
    return {provider.value: models for provider, models in AVAILABLE_MODELS.items()}


def get_default_models() -> Dict[str, str]:
    """デフォルトモデルを取得"""
    return {
        "openai": DEFAULT_OPENAI_MODEL,
        "gemini": DEFAULT_GEMINI_MODEL,
    }


@dataclass
class ToolCall:
    """ツール呼び出し情報"""
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class LLMResponse:
    """LLM応答"""
    content: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)
    finish_reason: str = ""

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class GeminiClient:
    """Google Gemini APIクライアント"""

    def __init__(self, model: str = "gemini-3-pro-preview"):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY is not set in environment variables")

        self.model = model

        # google-genai SDKを使用
        from google import genai
        self.genai = genai
        self.client = genai.Client(api_key=self.api_key)

    def generate_completion(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """テキスト生成"""
        from google.genai import types

        contents = []
        if system_message:
            contents.append(f"System: {system_message}\n\n")
        contents.append(prompt)

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents="".join(contents),
            config=config,
        )

        return response.text

    def generate_with_vision(
        self,
        prompt: str,
        images: List[Union[str, bytes]],
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """画像を含むプロンプトでLLMを呼び出す（Vision対応）"""
        from google.genai import types

        contents = []

        # システムメッセージを追加
        if system_message:
            contents.append(types.Content(
                role="user",
                parts=[types.Part(text=f"System: {system_message}")]
            ))

        # ユーザーメッセージ（テキスト + 画像）
        parts = [types.Part(text=prompt)]

        for image in images:
            if isinstance(image, bytes):
                parts.append(types.Part(
                    inline_data=types.Blob(
                        mime_type="image/png",
                        data=image,
                    )
                ))
            elif isinstance(image, str):
                if image.startswith("http"):
                    # URLの場合
                    parts.append(types.Part(
                        file_data=types.FileData(
                            file_uri=image,
                            mime_type="image/png",
                        )
                    ))
                elif os.path.exists(image):
                    with open(image, "rb") as f:
                        parts.append(types.Part(
                            inline_data=types.Blob(
                                mime_type="image/png",
                                data=f.read(),
                            )
                        ))

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents=parts,
            config=config,
        )

        return response.text

    def generate_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.3,
        max_tokens: int = 4000,
    ) -> "LLMResponse":
        """ツール使用可能なLLM呼び出し（Function Calling）"""
        from google.genai import types

        # メッセージをGemini形式に変換
        contents = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(text=f"System: {content}")]
                ))
            elif role == "user":
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(text=content)]
                ))
            elif role == "assistant":
                parts = []
                if content:
                    parts.append(types.Part(text=content))
                # tool_callsがあれば追加
                if "tool_calls" in msg:
                    for tc in msg["tool_calls"]:
                        parts.append(types.Part(
                            function_call=types.FunctionCall(
                                name=tc["function"]["name"],
                                args=json.loads(tc["function"]["arguments"]),
                            )
                        ))
                contents.append(types.Content(role="model", parts=parts))
            elif role == "tool":
                # ツール結果
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part(
                        function_response=types.FunctionResponse(
                            name=msg.get("name", "unknown"),
                            response=json.loads(msg.get("content", "{}")),
                        )
                    )]
                ))

        # ツール定義をGemini形式に変換
        gemini_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                func = tool["function"]
                gemini_tools.append(types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=func["name"],
                            description=func.get("description", ""),
                            parameters=func.get("parameters", {}),
                        )
                    ]
                ))

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
            tools=gemini_tools if gemini_tools else None,
        )

        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=config,
        )

        # 応答を解析
        tool_calls = []
        content_text = None

        if response.candidates and response.candidates[0].content:
            for part in response.candidates[0].content.parts:
                if hasattr(part, "text") and part.text:
                    content_text = part.text
                if hasattr(part, "function_call") and part.function_call:
                    fc = part.function_call
                    tool_calls.append(ToolCall(
                        id=f"call_{len(tool_calls)}",
                        name=fc.name,
                        arguments=dict(fc.args) if fc.args else {},
                    ))

        finish_reason = "stop"
        if tool_calls:
            finish_reason = "tool_calls"

        return LLMResponse(
            content=content_text,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
        )


class LLMClient:
    """マルチプロバイダー対応LLMクライアント"""

    def __init__(self, model: Optional[str] = None, provider: Optional[LLMProvider] = None):
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-5.1")
        self.provider = provider or get_provider_from_model(self.model)

        if self.provider == LLMProvider.GEMINI:
            self._init_gemini()
        else:
            self._init_openai()

    def _init_openai(self):
        """OpenAIクライアントを初期化"""
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not set in environment variables")
        self.client = OpenAI(api_key=self.api_key)
        self._gemini_client = None

    def _init_gemini(self):
        """Geminiクライアントを初期化"""
        self._gemini_client = GeminiClient(model=self.model)
        self.api_key = self._gemini_client.api_key
        self.client = None

    def generate_completion(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """LLMでテキストを生成"""
        # Geminiの場合は専用クライアントにルーティング
        if self.provider == LLMProvider.GEMINI:
            return self._gemini_client.generate_completion(
                prompt=prompt,
                system_message=system_message,
                temperature=temperature,
                max_tokens=max_tokens,
            )

        # OpenAIの場合
        messages = []

        if system_message:
            messages.append({"role": "system", "content": system_message})

        messages.append({"role": "user", "content": prompt})

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_tokens,
            )

            return response.choices[0].message.content

        except Exception as e:
            raise RuntimeError(f"LLM API call failed: {str(e)}")

    def generate_code(
        self,
        prompt: str,
        language: str = "python",
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """コード生成に特化したメソッド"""
        system_message = f"""あなたは{language}のコード生成エキスパートです。
高品質で実行可能なコードを生成してください。
コードには適切なエラーハンドリングとコメントを含めてください。"""

        if context:
            prompt = f"コンテキスト情報:\n{context}\n\n{prompt}"

        return self.generate_completion(
            prompt=prompt,
            system_message=system_message,
            temperature=0.3,
            max_tokens=2000,
        )

    def generate_with_vision(
        self,
        prompt: str,
        images: List[Union[str, bytes]],
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> str:
        """画像を含むプロンプトでLLMを呼び出す（Vision対応）

        Args:
            prompt: テキストプロンプト
            images: 画像のリスト（ファイルパス、URL、またはbytes）
            system_message: システムメッセージ
            temperature: 温度パラメータ
            max_tokens: 最大トークン数

        Returns:
            LLMの応答テキスト
        """
        # Geminiの場合は専用クライアントにルーティング
        if self.provider == LLMProvider.GEMINI:
            return self._gemini_client.generate_with_vision(
                prompt=prompt,
                images=images,
                system_message=system_message,
                temperature=temperature,
                max_tokens=max_tokens,
            )

        # OpenAIの場合
        messages = []

        if system_message:
            messages.append({"role": "system", "content": system_message})

        # ユーザーメッセージを構築（テキスト + 画像）
        content = [{"type": "text", "text": prompt}]

        for image in images:
            if isinstance(image, bytes):
                # バイトデータの場合、base64エンコード
                base64_image = base64.b64encode(image).decode("utf-8")
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{base64_image}",
                        "detail": "high",
                    }
                })
            elif isinstance(image, str):
                if image.startswith("http"):
                    # URLの場合
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": image, "detail": "high"}
                    })
                elif os.path.exists(image):
                    # ファイルパスの場合
                    with open(image, "rb") as f:
                        base64_image = base64.b64encode(f.read()).decode("utf-8")
                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{base64_image}",
                            "detail": "high",
                        }
                    })

        messages.append({"role": "user", "content": content})

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_tokens,
            )

            return response.choices[0].message.content

        except Exception as e:
            raise RuntimeError(f"LLM Vision API call failed: {str(e)}")

    def generate_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.3,
        max_tokens: int = 4000,
    ) -> LLMResponse:
        """ツール使用可能なLLM呼び出し（Function Calling）

        Args:
            messages: 会話履歴
            tools: ツール定義のリスト
            temperature: 温度パラメータ
            max_tokens: 最大トークン数

        Returns:
            LLMResponse: 応答（テキストまたはツール呼び出し）
        """
        # Geminiの場合は専用クライアントにルーティング
        if self.provider == LLMProvider.GEMINI:
            return self._gemini_client.generate_with_tools(
                messages=messages,
                tools=tools,
                temperature=temperature,
                max_tokens=max_tokens,
            )

        # OpenAIの場合
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=temperature,
                max_completion_tokens=max_tokens,
            )

            message = response.choices[0].message
            finish_reason = response.choices[0].finish_reason

            # ツール呼び出しがある場合
            tool_calls = []
            if message.tool_calls:
                for tc in message.tool_calls:
                    tool_calls.append(ToolCall(
                        id=tc.id,
                        name=tc.function.name,
                        arguments=json.loads(tc.function.arguments),
                    ))

            return LLMResponse(
                content=message.content,
                tool_calls=tool_calls,
                finish_reason=finish_reason,
            )

        except Exception as e:
            raise RuntimeError(f"LLM Tool Use API call failed: {str(e)}")

    def run_tool_loop(
        self,
        initial_prompt: str,
        system_message: str,
        tools: List[Dict[str, Any]],
        tool_executor: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        max_iterations: int = 20,
        on_tool_call: Optional[Callable[[str, Dict[str, Any], Dict[str, Any]], None]] = None,
    ) -> str:
        """ツール使用ループを実行

        LLMがツールを呼び出す限りループを続け、最終的なテキスト応答を返す。

        Args:
            initial_prompt: 初期プロンプト
            system_message: システムメッセージ
            tools: ツール定義のリスト
            tool_executor: ツール実行関数 (name, args) -> result
            max_iterations: 最大イテレーション数
            on_tool_call: ツール呼び出し時のコールバック（ログ用）

        Returns:
            最終的なLLMの応答テキスト
        """
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": initial_prompt},
        ]

        for i in range(max_iterations):
            response = self.generate_with_tools(messages, tools)

            if not response.has_tool_calls:
                # ツール呼び出しがない = 最終応答
                return response.content or ""

            # アシスタントのメッセージを履歴に追加
            assistant_message = {"role": "assistant", "content": response.content}
            if response.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        }
                    }
                    for tc in response.tool_calls
                ]
            messages.append(assistant_message)

            # 各ツールを実行
            for tc in response.tool_calls:
                result = tool_executor(tc.name, tc.arguments)

                # コールバック
                if on_tool_call:
                    on_tool_call(tc.name, tc.arguments, result)

                # ツール結果をメッセージに追加
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })

        # 最大イテレーション到達
        return "最大イテレーション数に到達しました。"

    def run_tool_loop_streaming(
        self,
        initial_prompt: str,
        system_message: str,
        tools: List[Dict[str, Any]],
        tool_executor: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        max_iterations: int = 20,
    ) -> Generator[Dict[str, Any], None, None]:
        """ツール使用ループをストリーミング実行

        各ステップの結果をyieldする。UI表示用。

        Yields:
            {"type": "tool_call", "name": str, "arguments": dict}
            {"type": "tool_result", "name": str, "result": dict}
            {"type": "thinking", "content": str}
            {"type": "final", "content": str}
        """
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": initial_prompt},
        ]

        for i in range(max_iterations):
            response = self.generate_with_tools(messages, tools)

            # 中間の思考があれば出力
            if response.content and response.has_tool_calls:
                yield {"type": "thinking", "content": response.content}

            if not response.has_tool_calls:
                yield {"type": "final", "content": response.content or ""}
                return

            # アシスタントのメッセージを履歴に追加
            assistant_message = {"role": "assistant", "content": response.content}
            if response.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        }
                    }
                    for tc in response.tool_calls
                ]
            messages.append(assistant_message)

            # 各ツールを実行
            for tc in response.tool_calls:
                yield {"type": "tool_call", "name": tc.name, "arguments": tc.arguments}

                result = tool_executor(tc.name, tc.arguments)

                yield {"type": "tool_result", "name": tc.name, "result": result}

                # ツール結果をLLMに送る際はサイズを制限（コンテキスト長超過を防止）
                result_json = json.dumps(result, ensure_ascii=False)
                max_result_size = 30000  # 約30KB
                if len(result_json) > max_result_size:
                    truncated_result = {
                        "success": result.get("success", True),
                        "truncated": True,
                        "message": f"結果が大きすぎるため切り詰めました（{len(result_json)} -> {max_result_size}文字）",
                        "data_preview": result_json[:max_result_size // 2] + "..." + result_json[-1000:],
                    }
                    result_json = json.dumps(truncated_result, ensure_ascii=False)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result_json,
                })

        yield {"type": "final", "content": "最大イテレーション数に到達しました。"}
