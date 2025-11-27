import pytest
import tempfile
import shutil
from pathlib import Path
from src.config.config_manager import ConfigManager
from src.config.template_manager import TemplateManager


@pytest.fixture
def temp_config_dir():
    """一時的な設定ディレクトリを作成"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir)


@pytest.fixture
def config_manager(temp_config_dir):
    """ConfigManagerのテスト用インスタンス"""
    return ConfigManager(config_dir=temp_config_dir)


@pytest.fixture
def template_manager():
    """TemplateManagerのテスト用インスタンス"""
    temp_dir = tempfile.mkdtemp()
    manager = TemplateManager(template_dir=temp_dir)
    yield manager
    shutil.rmtree(temp_dir)


def test_add_network_target(config_manager):
    """
    ネットワーク監視対象追加テスト

    検証項目:
    - 正常にネットワーク監視対象を追加できる
    - 追加された対象が設定に含まれる
    """
    target = {
        "url": "https://test.example.com",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }

    result = config_manager.add_target("network", target)
    assert result is True

    # 追加されたことを確認
    config = config_manager.load_config("network")
    assert any(t["url"] == target["url"] for t in config.targets)

    print(f"\n✓ ネットワーク監視対象を追加: {target['url']}")


def test_add_network_target_with_headers(config_manager):
    """
    ヘッダー付きネットワーク監視対象追加テスト

    検証項目:
    - カスタムヘッダーを含む監視対象を追加できる
    """
    target = {
        "url": "https://api.example.com",
        "method": "GET",
        "timeout": 10,
        "expected_status": 200,
        "headers": {
            "User-Agent": "LocalServiceGuardian/1.0",
            "Accept": "application/json"
        }
    }

    result = config_manager.add_target("network", target)
    assert result is True

    config = config_manager.load_config("network")
    added_target = next((t for t in config.targets if t["url"] == target["url"]), None)
    assert added_target is not None
    assert "headers" in added_target
    assert added_target["headers"]["User-Agent"] == "LocalServiceGuardian/1.0"

    print(f"\n✓ ヘッダー付き監視対象を追加: {len(target['headers'])}個のヘッダー")


def test_duplicate_target(config_manager):
    """
    重複チェックテスト

    検証項目:
    - 同じURLの監視対象を重複追加できない
    - ValueErrorが発生する
    """
    target = {
        "url": "https://duplicate-test.example.com",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }

    config_manager.add_target("network", target)

    with pytest.raises(ValueError, match="重複"):
        config_manager.add_target("network", target)

    print("\n✓ 重複チェックが正常に動作")


def test_delete_target(config_manager):
    """
    監視対象削除テスト

    検証項目:
    - 監視対象を正常に削除できる
    - 削除後の対象数が減少する
    """
    # まず追加
    target = {
        "url": "https://delete-test.example.com",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }
    config_manager.add_target("network", target)

    config = config_manager.load_config("network")
    initial_count = len(config.targets)

    # 削除
    result = config_manager.delete_target("network", initial_count - 1)
    assert result is True

    config = config_manager.load_config("network")
    assert len(config.targets) == initial_count - 1

    print(f"\n✓ 監視対象を削除: {initial_count} → {len(config.targets)}")


def test_update_target(config_manager):
    """
    監視対象更新テスト

    検証項目:
    - 既存の監視対象を更新できる
    """
    # 追加
    target = {
        "url": "https://update-test.example.com",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }
    config_manager.add_target("network", target)

    # 更新
    updated_target = {
        "url": "https://update-test.example.com",
        "method": "POST",
        "timeout": 15,
        "expected_status": 201
    }

    config = config_manager.load_config("network")
    index = next(i for i, t in enumerate(config.targets) if t["url"] == target["url"])

    result = config_manager.update_target("network", index, updated_target)
    assert result is True

    config = config_manager.load_config("network")
    updated = config.targets[index]
    assert updated["method"] == "POST"
    assert updated["timeout"] == 15

    print(f"\n✓ 監視対象を更新: GET → POST, timeout 5 → 15")


def test_add_service_target(config_manager):
    """
    サービス監視対象追加テスト

    検証項目:
    - サービス層の監視対象を追加できる
    """
    target = {
        "type": "database",
        "host": "localhost",
        "port": 5432,
        "database": "testdb",
        "timeout": 30
    }

    result = config_manager.add_target("service", target)
    assert result is True

    config = config_manager.load_config("service")
    assert any(
        t["type"] == "database" and t["host"] == "localhost" and t["port"] == 5432
        for t in config.targets
    )

    print(f"\n✓ サービス監視対象を追加: {target['type']}@{target['host']}:{target['port']}")


def test_add_cloud_target(config_manager):
    """
    クラウド監視対象追加テスト

    検証項目:
    - クラウド層の監視対象を追加できる
    """
    target = {
        "provider": "aws",
        "service": "s3",
        "region": "us-east-1"
    }

    result = config_manager.add_target("cloud", target)
    assert result is True

    config = config_manager.load_config("cloud")
    assert any(
        t["provider"] == "aws" and t["service"] == "s3"
        for t in config.targets
    )

    print(f"\n✓ クラウド監視対象を追加: {target['provider']}/{target['service']}")


def test_export_import_config(config_manager):
    """
    設定のエクスポート/インポートテスト

    検証項目:
    - JSON形式でエクスポートできる
    - エクスポートしたデータをインポートできる
    """
    # 複数の監視対象を追加
    targets = [
        {
            "url": "https://example1.com",
            "method": "GET",
            "timeout": 5,
            "expected_status": 200
        },
        {
            "url": "https://example2.com",
            "method": "POST",
            "timeout": 10,
            "expected_status": 201
        }
    ]

    for target in targets:
        config_manager.add_target("network", target)

    # エクスポート
    exported = config_manager.export_config("network", format="json")
    assert exported is not None
    assert "example1.com" in exported
    assert "example2.com" in exported

    # インポート用の一時ConfigManager
    import tempfile
    temp_dir = tempfile.mkdtemp()
    import_manager = ConfigManager(config_dir=temp_dir)

    # インポート
    count = import_manager.import_targets("network", exported, format="json")
    assert count == 2

    # 確認
    imported_config = import_manager.load_config("network")
    assert len(imported_config.targets) == 2

    shutil.rmtree(temp_dir)

    print(f"\n✓ エクスポート/インポート成功: {count}件")


def test_template_save_load(template_manager):
    """
    テンプレート保存/読み込みテスト

    検証項目:
    - テンプレートを保存できる
    - 保存したテンプレートを読み込める
    """
    target = {
        "url": "https://api.example.com/health",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }

    result = template_manager.save_template("api_health", "network", target)
    assert result is True

    loaded = template_manager.load_template("api_health", "network")
    assert loaded["name"] == "api_health"
    assert loaded["layer"] == "network"
    assert loaded["target"]["url"] == target["url"]

    print(f"\n✓ テンプレート保存/読み込み成功: api_health")


def test_template_list(template_manager):
    """
    テンプレート一覧取得テスト

    検証項目:
    - 保存されたテンプレートの一覧を取得できる
    """
    templates = [
        ("template1", {"url": "https://example1.com", "method": "GET", "timeout": 5, "expected_status": 200}),
        ("template2", {"url": "https://example2.com", "method": "POST", "timeout": 10, "expected_status": 201}),
    ]

    for name, target in templates:
        template_manager.save_template(name, "network", target)

    template_list = template_manager.list_templates("network")
    assert "template1" in template_list
    assert "template2" in template_list

    print(f"\n✓ テンプレート一覧取得: {len(template_list)}件")


def test_template_delete(template_manager):
    """
    テンプレート削除テスト

    検証項目:
    - テンプレートを削除できる
    """
    target = {
        "url": "https://delete.example.com",
        "method": "GET",
        "timeout": 5,
        "expected_status": 200
    }

    template_manager.save_template("delete_me", "network", target)

    result = template_manager.delete_template("delete_me", "network")
    assert result is True

    template_list = template_manager.list_templates("network")
    assert "delete_me" not in template_list

    print("\n✓ テンプレート削除成功")


def test_default_templates(template_manager):
    """
    デフォルトテンプレート取得テスト

    検証項目:
    - デフォルトテンプレートが提供されている
    - 各層にテンプレートが存在する
    """
    defaults = TemplateManager.get_default_templates()

    assert "network" in defaults
    assert "service" in defaults
    assert "cloud" in defaults

    assert len(defaults["network"]) > 0
    assert len(defaults["service"]) > 0
    assert len(defaults["cloud"]) > 0

    print(f"\n✓ デフォルトテンプレート取得:")
    print(f"  - network: {len(defaults['network'])}件")
    print(f"  - service: {len(defaults['service'])}件")
    print(f"  - cloud: {len(defaults['cloud'])}件")
