# Auto E2E Test

LLM駆動の多層サービス監視システム。複数の監視レイヤー（クラウド、サービス、ネットワーク、コード、ビジネス）を持ち、異常検知時にLLMがPlaywrightテストを自動生成して問題を切り分けます。

## 目次

- [概要](#概要)
- [主な機能](#主な機能)
- [システムアーキテクチャ](#システムアーキテクチャ)
- [環境構築](#環境構築)
- [コマンド一覧](#コマンド一覧)
- [UIの使い方](#uiの使い方)
- [設定](#設定)
- [開発者向け情報](#開発者向け情報)

---

## 概要

Auto E2E Testは、サービス監視とLLMによる自動テスト生成を組み合わせた監視システムです。

### 主な特徴

- **多層監視**: クラウド、サービス、ネットワーク、コード、ビジネスの5層で監視
- **LLM駆動**: OpenAI (gpt-5.1) と Google Gemini (gemini-3-pro-preview) をサポート
- **自動テスト生成**: 異常検知時にPlaywrightテストを自動生成
- **シナリオベース監視**: LLMがサイトを探索し、ユーザーフローを自動生成・実行
- **RAGによるインシデント通知**: 過去のインシデント情報を参照して通知メッセージを生成

---

## 主な機能

### 1. ダッシュボード
各監視層のステータス（成功/失敗率）と最近のインシデント一覧を表示。

### 2. 監視実行
5つの監視層を手動で実行:
- **Cloud層**: AWS/GCPのAPI疎通確認
- **Service層**: ECS/EC2/RDS等の死活監視
- **Network層**: HTTP/ping監視
- **Code層**: pytestによるユニットテスト実行
- **Business層**: Playwrightによる画面操作テスト

### 3. インシデント作成
手動でインシデントを作成し、RAGを使用して通知メッセージを自動生成。

### 4. 生成されたテスト
LLMが自動生成したPlaywrightテストの一覧とコードを確認。

### 5. 監視対象管理
各監視層の対象（URL、サービス、クラウドリソース）を追加・削除・テスト。

### 6. サイト監視 (browser-use)
LLM駆動のブラウザ自動操作による監視:
- **タスク実行**: 監視チェック、サイト探索、機能テスト、ログイン確認
- **サイト管理**: 認証情報を暗号化して保存
- **定期実行**: スケジュールを設定して自動実行

### 7. シナリオ監視
LLMがサイトを探索し、ユーザーフローを自動生成・実行:

```
[監視を実行]
     |
     v
+-------------------+
| 1. Agent初期化    |  LLMモデル設定、ブラウザ準備
+-------------------+
     |
     v
+-------------------+
| 2. ブラウザ起動   |  対象URLにアクセス
+-------------------+
     |
     v
+-------------------+
| 3. LLM+Toolループ |  画面認識 -> アクション決定 -> 実行 -> 繰り返し
+-------------------+
     |
     v
+-------------------+
| 4. 結果レポート   |  スクリーンショット保存、結果をUIに表示
+-------------------+
```

#### 実行モード
- **ハイブリッド（推奨）**: 定義済みシナリオ実行 + 新規探索
- **探索のみ**: 新しいユーザーフローを発見
- **定義済みのみ**: 保存済みシナリオのみ実行

#### 粒度
- **詳細**: 細かいステップで検証
- **サラッと**: 主要なフローのみ検証

---

## システムアーキテクチャ

```
auto_e2e_test/
|
+-- src/
|   +-- monitor/           # 監視コア
|   |   +-- orchestrator.py    # 監視オーケストレーター
|   |   +-- runners/           # 各層の監視Runner
|   |   |   +-- cloud_runner.py
|   |   |   +-- service_runner.py
|   |   |   +-- network_runner.py
|   |   |   +-- code_runner.py
|   |   |   +-- business_runner.py
|   |   +-- configs/           # YAML設定ファイル
|   |
|   +-- llm/               # LLM連携
|   |   +-- client.py          # マルチプロバイダーLLMクライアント
|   |   +-- test_generator.py  # テストコード生成
|   |   +-- anomaly_handler.py # 異常検知ハンドラ
|   |
|   +-- rag/               # RAG (検索拡張生成)
|   |   +-- embeddings.py      # 埋め込みベクトル生成
|   |   +-- vector_store.py    # ベクトルストア
|   |   +-- incident_search.py # インシデント検索
|   |   +-- incident_manager.py
|   |
|   +-- browser_agent/     # browser-use連携
|   |   +-- agent.py           # サイト監視Agent
|   |   +-- site_config.py     # サイト設定・認証情報管理
|   |
|   +-- scenario_monitor/  # シナリオベース監視
|   |   +-- scenario_monitor.py  # メイン監視クラス
|   |   +-- scenario_runner.py   # シナリオ実行
|   |   +-- scenario_store.py    # シナリオ保存
|   |   +-- models.py            # データモデル
|   |
|   +-- storage/           # データ永続化
|   |   +-- db.py              # DB接続
|   |   +-- models.py          # SQLAlchemyモデル
|   |   +-- repositories.py    # リポジトリ
|   |
|   +-- ui/                # Gradio UI
|   |   +-- gradio_app.py      # メインアプリ
|   |   +-- site_monitor_tab.py
|   |   +-- scenario_monitor_tab.py
|   |   +-- target_management_tab.py
|   |
|   +-- generated_tests/   # LLM生成テスト保存先
|       +-- playwright/
|       +-- explorer/
|
+-- storage/               # データストレージ
|   +-- explorer/              # サイト設定・認証情報
|   |   +-- sites.json
|   |   +-- secrets.enc        # 暗号化された認証情報
|   +-- site_scenarios/        # シナリオ定義
|
+-- tests/                 # テストコード
+-- debug/                 # デバッグ用スクリプト
+-- docs/                  # ドキュメント
```

### データベーススキーマ

| テーブル | 説明 |
|---------|------|
| monitor_results | 監視結果（層、対象、ステータス、エラー） |
| test_runs | テスト実行結果 |
| incidents | インシデント情報 |
| generated_tests | LLM生成テスト |
| scenario_monitor_runs | シナリオ監視実行履歴 |
| scenario_execution_results | シナリオ実行結果 |

---

## 環境構築

### 前提条件

- Python 3.11以上
- [go-task](https://taskfile.dev/) (タスクランナー)
- uv (Pythonパッケージマネージャー)

### go-taskのインストール

```bash
# macOS
brew install go-task/tap/go-task

# Linux
sh -c "$(curl --location https://taskfile.dev/install.sh)" -- -d -b /usr/local/bin

# Windows (Scoop)
scoop install task
```

### クイックスタート

```bash
# 1. リポジトリのクローン
git clone <repository-url>
cd auto_e2e_test

# 2. セットアップ（仮想環境作成、依存関係インストール、Playwright、DB初期化）
task setup

# 3. 環境変数を設定
cp .env.example .env
# .envファイルを編集してAPIキーを設定

# 4. UIを起動
task ui
```

ブラウザで http://localhost:7860 にアクセス。

### 環境変数の設定

`.env`ファイルを編集:

```env
# OpenAI API（必須）
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxx

# Google Gemini API（オプション）
GOOGLE_API_KEY=AIzaxxxxxxxxxxxxxxxxxxxxxxx

# デフォルトモデル（オプション）
OPENAI_MODEL=gpt-5.1
LLM_MODEL=gpt-5.1
```

---

## コマンド一覧

全てのコマンドは`task`で実行します。`task help`で一覧を表示できます。

### セットアップ

| コマンド | 説明 |
|---------|------|
| `task setup` | プロジェクトの初期セットアップ |
| `task setup:dev` | 開発環境のセットアップ（フル） |

### データベース

| コマンド | 説明 |
|---------|------|
| `task db:init` | データベースを初期化 |
| `task db:reset` | データベースをリセット（全データ削除） |

### UI起動

| コマンド | 説明 |
|---------|------|
| `task ui` | Gradio UIを起動 |
| `task ui:dev` | 開発モードで起動（リロード有効） |

### 監視実行

| コマンド | 説明 |
|---------|------|
| `task monitor:all` | すべての監視層を実行 |
| `task monitor:cloud` | Cloud層の監視を実行 |
| `task monitor:service` | Service層の監視を実行 |
| `task monitor:network` | Network層の監視を実行 |
| `task monitor:code` | Code層の監視を実行 |
| `task monitor:business` | Business層の監視を実行 |

### シナリオ監視

| コマンド | 説明 |
|---------|------|
| `task scenario:run URL=https://example.com` | シナリオ監視を実行 |
| `task scenario:run URL=https://example.com MODEL=gemini-3-pro-preview` | Geminiで実行 |
| `task scenario:list` | 登録済みシナリオサイト一覧を表示 |

### サイト監視

| コマンド | 説明 |
|---------|------|
| `task site:list` | 登録サイト一覧を表示 |
| `task site:run SITE_ID=xxxx` | サイト監視を実行 |
| `task site:run SITE_ID=xxxx HEADLESS=False` | ブラウザ表示で実行 |

### 認証情報

| コマンド | 説明 |
|---------|------|
| `task credential:show SITE_ID=xxxx` | サイトの認証情報を表示 |

### テスト

| コマンド | 説明 |
|---------|------|
| `task test` | 全テストを実行 |
| `task test:unit` | ユニットテストのみ実行 |
| `task test:integration` | 統合テストのみ実行 |
| `task test:cov` | カバレッジ付きでテスト実行 |
| `task test:e2e` | Playwright E2Eテストを実行 |
| `task test:scenario` | シナリオ監視のテストを実行 |
| `task test:file FILE=tests/test_xxx.py` | 特定のテストファイルを実行 |

### コード品質

| コマンド | 説明 |
|---------|------|
| `task lint` | コードの静的解析 |
| `task format` | コードのフォーマット |
| `task typecheck` | 型チェック |
| `task check` | lint + typecheck を実行 |

### デバッグ

| コマンド | 説明 |
|---------|------|
| `task debug SCRIPT=xxx.py` | デバッグスクリプトを実行 |
| `task debug:db` | データベース接続テスト |

### クリーンアップ

| コマンド | 説明 |
|---------|------|
| `task clean` | キャッシュとビルドファイルを削除 |
| `task clean:screenshots` | スクリーンショットを削除 |
| `task clean:generated` | 生成されたテストファイルを削除 |
| `task clean:all` | 全てのキャッシュ・生成ファイルを削除 |

---

## UIの使い方

### ダッシュボード

1. UIを起動すると最初に表示
2. 「ステータス更新」で最新の監視結果を取得
3. 各層の成功/失敗率を確認

### 監視実行

1. 「監視実行」タブを選択
2. 監視層をドロップダウンから選択（cloud/service/network/code/business）
3. 「監視を実行」ボタンをクリック
4. 結果が下部に表示

### サイト監視

1. 「サイト監視」タブを選択
2. 「サイト管理」でサイトを登録（URL、認証情報など）
3. 「タスク実行」でサイトを選択
4. タスクタイプを選択（監視チェック/サイト探索/機能テスト/ログイン確認）
5. 「実行」ボタンをクリック

### シナリオ監視

1. 「シナリオ監視」タブを選択
2. サイトURLを入力
3. LLMモデルを選択（gpt-5.1/gemini-3-pro-preview等）
4. 実行モードと粒度を選択
5. 認証が必要な場合はログイン情報を入力
6. 「監視を実行」ボタンをクリック
7. 実行中はLLMが自動的にサイトを探索・操作
8. 完了後、結果とスクリーンショットが表示

### 監視対象管理

1. 「監視対象管理」タブを選択
2. 監視層を選択
3. 「新しい監視対象を追加」で対象を追加
4. 「接続テスト」で疎通確認

---

## 設定

### LLMモデル

サポートしているモデル:

| プロバイダー | モデル | 説明 |
|-------------|--------|------|
| OpenAI | gpt-5.1 | デフォルト推奨 |
| OpenAI | gpt-4o | 高速 |
| OpenAI | gpt-4o-mini | 軽量 |
| Gemini | gemini-3-pro-preview | デフォルト推奨 |
| Gemini | gemini-2.5-pro | 高性能 |
| Gemini | gemini-2.5-flash | 高速 |

### 監視設定ファイル

`src/monitor/configs/`配下のYAMLファイルで監視対象を設定:

```yaml
# network.yaml
targets:
  - url: https://example.com
    method: GET
    timeout: 10
    expected_status: 200
```

### 認証情報の暗号化

サイト監視の認証情報は`storage/explorer/secrets.enc`に暗号化されて保存されます。
マスターキーは`storage/.master_key`に保存されます。

---

## 開発者向け情報

### テストの実行

```bash
# 全テスト実行
task test

# カバレッジ付き
task test:cov

# 特定のファイル
task test:file FILE=tests/test_scenario_monitor.py
```

### コード品質

```bash
# フォーマット
task format

# リント
task lint

# 型チェック
task typecheck

# 全チェック
task check
```

### 新しい監視層の追加

1. `src/monitor/runners/`に新しいRunnerを作成
2. `BaseRunner`を継承
3. `orchestrator.py`にRunnerを登録
4. `configs/`に設定ファイルを追加

### LLMテスト生成のカスタマイズ

`src/llm/prompts.py`でプロンプトをカスタマイズ:

```python
PLAYWRIGHT_TEST_PROMPT = """
あなたは Playwright の専門家です。
以下の条件で原因切り分け用のテストコードを生成してください：
- pytest 形式
- sync_playwright を使用
- wait_for_selector を必ず含む
- エラー時は screenshot を保存
"""
```

---

## トラブルシューティング

### git pull後にエラーが発生する

依存関係が更新された場合、`uv sync`を実行して依存関係を再インストールしてください:

```bash
uv sync
```

### ポート7860が使用中

```bash
lsof -ti:7860 | xargs kill -9
```

### Playwrightのブラウザがインストールされていない

```bash
task setup  # または
.venv/bin/playwright install chromium
```

### OpenAI APIエラー

1. `.env`の`OPENAI_API_KEY`を確認
2. APIキーの有効期限を確認
3. 使用量制限を確認

### Gemini APIエラー

1. `.env`の`GOOGLE_API_KEY`を確認
2. Google Cloud Consoleで Generative Language API が有効か確認

---

