import yaml
from typing import List, Dict, Optional
from pathlib import Path
from pydantic import BaseModel, HttpUrl, ValidationError


class NetworkTarget(BaseModel):
    """ネットワーク監視対象"""
    url: HttpUrl
    method: str = "GET"
    timeout: int = 10
    expected_status: Optional[int] = 200
    headers: Optional[Dict[str, str]] = None


class ServiceTarget(BaseModel):
    """サービス監視対象"""
    type: str
    host: str
    port: Optional[int] = None
    database: Optional[str] = None
    timeout: Optional[int] = 30


class CloudTarget(BaseModel):
    """クラウド監視対象"""
    provider: str  # aws, gcp
    service: str
    region: Optional[str] = None


class MonitoringConfig(BaseModel):
    """監視設定"""
    layer: str
    targets: List[Dict]


class ConfigManager:
    """設定ファイル管理"""

    def __init__(self, config_dir: str = "src/monitor/configs"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def load_config(self, layer: str) -> MonitoringConfig:
        """設定ファイルの読み込み"""
        config_file = self.config_dir / f"{layer}.yaml"

        if not config_file.exists():
            return MonitoringConfig(layer=layer, targets=[])

        with open(config_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        return MonitoringConfig(
            layer=layer,
            targets=data.get("targets", [])
        )

    def save_config(self, layer: str, config: MonitoringConfig) -> bool:
        """設定ファイルの保存"""
        config_file = self.config_dir / f"{layer}.yaml"

        data = {
            "targets": config.targets
        }

        try:
            with open(config_file, "w", encoding="utf-8") as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
            return True
        except Exception as e:
            print(f"設定保存エラー: {e}")
            return False

    def add_target(self, layer: str, target: Dict) -> bool:
        """監視対象を追加"""
        config = self.load_config(layer)

        # バリデーション
        if not self._validate_target(layer, target):
            return False

        # 重複チェック
        if self._is_duplicate(config.targets, target, layer):
            raise ValueError("重複する監視対象が存在します")

        config.targets.append(target)
        return self.save_config(layer, config)

    def update_target(self, layer: str, index: int, target: Dict) -> bool:
        """監視対象を更新"""
        config = self.load_config(layer)

        if index < 0 or index >= len(config.targets):
            raise IndexError("指定されたインデックスが範囲外です")

        if not self._validate_target(layer, target):
            return False

        config.targets[index] = target
        return self.save_config(layer, config)

    def delete_target(self, layer: str, index: int) -> bool:
        """監視対象を削除"""
        config = self.load_config(layer)

        if index < 0 or index >= len(config.targets):
            raise IndexError("指定されたインデックスが範囲外です")

        config.targets.pop(index)
        return self.save_config(layer, config)

    def get_target(self, layer: str, index: int) -> Dict:
        """指定インデックスの監視対象を取得"""
        config = self.load_config(layer)

        if index < 0 or index >= len(config.targets):
            raise IndexError("指定されたインデックスが範囲外です")

        return config.targets[index]

    def _validate_target(self, layer: str, target: Dict) -> bool:
        """ターゲットのバリデーション"""
        try:
            if layer == "network":
                NetworkTarget(**target)
            elif layer == "service":
                ServiceTarget(**target)
            elif layer == "cloud":
                CloudTarget(**target)
            # code, businessは柔軟な設定を許可
            return True
        except ValidationError as e:
            print(f"バリデーションエラー: {e}")
            return False

    def _is_duplicate(self, targets: List[Dict], new_target: Dict, layer: str) -> bool:
        """重複チェック"""
        for target in targets:
            if layer == "network":
                if target.get("url") == new_target.get("url"):
                    return True
            elif layer == "service":
                if (target.get("type") == new_target.get("type") and
                    target.get("host") == new_target.get("host") and
                    target.get("port") == new_target.get("port")):
                    return True
            elif layer == "cloud":
                if (target.get("provider") == new_target.get("provider") and
                    target.get("service") == new_target.get("service") and
                    target.get("region") == new_target.get("region")):
                    return True
        return False

    def export_config(self, layer: str, format: str = "json") -> str:
        """設定をエクスポート"""
        import json

        config = self.load_config(layer)

        if format == "json":
            return json.dumps(config.model_dump(), indent=2, ensure_ascii=False)
        elif format == "yaml":
            return yaml.dump(config.model_dump(), allow_unicode=True)
        else:
            raise ValueError(f"未対応のフォーマット: {format}")

    def import_targets(self, layer: str, data: str, format: str = "json") -> int:
        """監視対象をインポート"""
        import json

        if format == "json":
            imported_data = json.loads(data)
        elif format == "yaml":
            imported_data = yaml.safe_load(data)
        else:
            raise ValueError(f"未対応のフォーマット: {format}")

        config = self.load_config(layer)
        targets = imported_data.get("targets", [])

        added_count = 0
        for target in targets:
            if self._validate_target(layer, target):
                if not self._is_duplicate(config.targets, target, layer):
                    config.targets.append(target)
                    added_count += 1

        self.save_config(layer, config)
        return added_count

    def test_connection(self, layer: str, target: Dict) -> Dict[str, any]:
        """接続テスト"""
        if layer == "network":
            import requests
            try:
                url = str(target.get("url"))
                method = target.get("method", "GET")
                timeout = target.get("timeout", 10)

                response = requests.request(method, url, timeout=timeout)

                return {
                    "success": True,
                    "status_code": response.status_code,
                    "response_time_ms": int(response.elapsed.total_seconds() * 1000),
                    "message": f"接続成功: {response.status_code}"
                }
            except Exception as e:
                return {
                    "success": False,
                    "message": f"接続失敗: {str(e)}"
                }
        else:
            return {
                "success": True,
                "message": f"{layer}層の接続テストは未実装です"
            }
