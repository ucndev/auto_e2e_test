# Explorer - LLM自律サイト探索・テスト生成

## 概要

Explorerモジュールは、URLを指定するだけでLLMがサイトを分析し、自動的にE2Eテストを生成・実行するシステムです。

## 主要機能

### 1. サイト分析 (SiteAnalyzer)

Playwrightでサイトにアクセスし、以下の情報を抽出:

- ページ構造（ヘッダー、ナビゲーション、フォーム等）
- フォーム要素と入力フィールド
- リンクとボタン
- インタラクティブ要素
- メタ情報
- スクリーンショット

### 2. テスト計画生成 (TestPlanner)

LLM (gpt-5.1) がサイト分析結果を基に:

- テストすべき機能を判断
- テストシナリオを生成
- 優先度を設定
- 具体的なステップを定義

### 3. テスト実行 (PlaywrightExecutor)

- シナリオからPlaywrightテストコードを生成
- テストを実行
- エラー時はスクリーンショットを保存
- 結果をDBに記録

### 4. レポート生成 (ReportGenerator)

- 実行結果のサマリー
- 失敗テストのLLM分析
- Slack等への通知メッセージ生成

### 5. 定期実行 (TestScheduler)

- 成功したテストを定期実行に登録
- hourly / daily / weekly / カスタム間隔
- バックグラウンド実行

## 使い方

### UI経由

1. Gradio UIの「サイト探索」タブを開く
2. URLを入力
3. オプションでサイト名、テスト観点を指定
4. 「探索・テスト開始」をクリック

### コード経由

```python
from src.explorer.orchestrator import ExplorerOrchestrator

orchestrator = ExplorerOrchestrator(headless=True)

# 完全な探索・テスト実行
result = orchestrator.explore_and_test(
    url="https://example.com",
    site_name="My Site",
    user_hints="ログインフローをテスト",  # オプション
    max_scenarios=5,
    execute_tests=True,
)

print(f"ステータス: {result.status}")
print(f"レポート: {result.report_path}")
```

### 分析のみ

```python
result = orchestrator.explore_only(
    url="https://example.com",
    site_name="My Site",
)
```

### テスト計画のみ

```python
result = orchestrator.plan_only(
    url="https://example.com",
    user_hints="検索機能を重点的に",
    max_scenarios=10,
)
```

## サイト設定管理

### 認証が必要なサイト

```python
from src.explorer.site_config import SiteConfigManager

manager = SiteConfigManager()

# フォームログインが必要なサイトを登録
site = manager.add_site(
    name="My App",
    url="https://myapp.example.com",
    auth_type="form_login",
    credential={
        "auth_type": "form_login",
        "username": "testuser",
        "password": "testpass",
        "login_url": "https://myapp.example.com/login",
        "username_selector": "#email",
        "password_selector": "#password",
        "submit_selector": "button[type='submit']",
        "success_indicator": ".dashboard",  # ログイン成功を示すセレクタ
    },
    test_hints="ダッシュボードの表示を確認",
)
```

### 認証タイプ

- `none`: 認証なし
- `form_login`: フォームログイン
- `basic`: Basic認証
- `bearer`: Bearerトークン
- `cookie`: Cookieベース

### セッション管理

- ログイン成功後、Playwright storageStateを保存
- 次回テスト時に自動復元
- 保存先: `storage/playwright_sessions/{site_id}.json`

## 定期実行

### スケジュール登録

```python
from src.explorer.scheduler import TestScheduler

scheduler = TestScheduler()

# 探索結果から定期実行を作成
sched = scheduler.create_schedule_from_result(
    exploration_result=result,
    scenario_index=0,  # 最初のシナリオ
    interval="daily",
)
```

### 間隔オプション

- `hourly`: 1時間ごと
- `daily`: 1日ごと
- `weekly`: 1週間ごと
- `custom`: カスタム（分単位で指定）

### バックグラウンド実行

```python
scheduler.start_background_runner(check_interval_seconds=60)
# ...
scheduler.stop_background_runner()
```

## ディレクトリ構造

```
src/explorer/
  __init__.py
  site_config.py       # サイト設定・認証情報管理
  site_analyzer.py     # Playwrightでサイト分析
  test_planner.py      # LLMでテスト計画生成
  playwright_executor.py  # テスト実行
  report_generator.py  # レポート生成
  orchestrator.py      # 全体統合
  scheduler.py         # 定期実行

storage/
  explorer/            # サイト設定（暗号化）
  playwright_sessions/ # セッション保存
  screenshots/         # スクリーンショット
  reports/             # レポート
  exploration_results/ # 探索結果JSON
  scheduler/           # スケジュール設定
```

## セキュリティ

### 認証情報の暗号化

- Fernet暗号化（AES-128-CBC）
- マスターキーはPBKDF2で派生
- マスターキーファイル: `storage/.master_key`
- 環境変数 `EXPLORER_MASTER_KEY` でも指定可能

### 注意事項

- `.master_key`はgitignoreに追加すること
- 本番環境では環境変数でマスターキーを管理
- 認証情報のエクスポート時はマスク処理

## テストカテゴリ

LLMが判断するテストカテゴリ:

| カテゴリ | 説明 |
|---------|------|
| navigation | ページ遷移 |
| form_submission | フォーム送信 |
| authentication | 認証フロー |
| search | 検索機能 |
| user_flow | ユーザーフロー |
| error_handling | エラーハンドリング |
| accessibility | アクセシビリティ |
| performance | パフォーマンス |
| visual | 表示確認 |

## トラブルシューティング

### テストが失敗する

1. スクリーンショットを確認（`storage/screenshots/`）
2. セレクタが正しいか確認
3. タイムアウトを調整
4. `execute_inline`でデバッグ実行

### セッションが切れる

1. `site_config.delete_session(site_id)`で削除
2. 再度ログイン実行

### LLMがうまく判断しない

1. `user_hints`でテスト観点を明示
2. より具体的なURLを指定（トップページではなく機能ページ）
