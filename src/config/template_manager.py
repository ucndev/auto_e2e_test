import json
from pathlib import Path
from typing import Dict, List


class TemplateManager:
    """監視対象テンプレート管理"""

    def __init__(self, template_dir: str = "data/templates"):
        self.template_dir = Path(template_dir)
        self.template_dir.mkdir(parents=True, exist_ok=True)

    def save_template(self, name: str, layer: str, target: Dict) -> bool:
        """テンプレートを保存"""
        template_file = self.template_dir / f"{layer}_{name}.json"

        template_data = {
            "name": name,
            "layer": layer,
            "target": target
        }

        try:
            with open(template_file, "w", encoding="utf-8") as f:
                json.dump(template_data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"テンプレート保存エラー: {e}")
            return False

    def load_template(self, name: str, layer: str) -> Dict:
        """テンプレートを読み込み"""
        template_file = self.template_dir / f"{layer}_{name}.json"

        if not template_file.exists():
            raise FileNotFoundError(f"テンプレートが見つかりません: {name}")

        with open(template_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_templates(self, layer: str) -> List[str]:
        """テンプレート一覧を取得"""
        templates = []

        for file in self.template_dir.glob(f"{layer}_*.json"):
            template_name = file.stem.replace(f"{layer}_", "")
            templates.append(template_name)

        return templates

    def delete_template(self, name: str, layer: str) -> bool:
        """テンプレートを削除"""
        template_file = self.template_dir / f"{layer}_{name}.json"

        if template_file.exists():
            template_file.unlink()
            return True
        return False

    @staticmethod
    def get_default_templates() -> Dict[str, List[Dict]]:
        """デフォルトテンプレートを取得"""
        return {
            "network": [
                {
                    "name": "HTTP GET",
                    "target": {
                        "url": "https://example.com",
                        "method": "GET",
                        "timeout": 10,
                        "expected_status": 200
                    }
                },
                {
                    "name": "API Health Check",
                    "target": {
                        "url": "https://api.example.com/health",
                        "method": "GET",
                        "timeout": 5,
                        "expected_status": 200
                    }
                },
                {
                    "name": "API with Headers",
                    "target": {
                        "url": "https://api.example.com/v1/status",
                        "method": "GET",
                        "timeout": 10,
                        "expected_status": 200,
                        "headers": {
                            "User-Agent": "LocalServiceGuardian/1.0",
                            "Accept": "application/json"
                        }
                    }
                }
            ],
            "service": [
                {
                    "name": "PostgreSQL Connection",
                    "target": {
                        "type": "database",
                        "host": "localhost",
                        "port": 5432,
                        "database": "mydb",
                        "timeout": 30
                    }
                },
                {
                    "name": "MySQL Connection",
                    "target": {
                        "type": "database",
                        "host": "localhost",
                        "port": 3306,
                        "database": "mydb",
                        "timeout": 30
                    }
                },
                {
                    "name": "Redis Connection",
                    "target": {
                        "type": "redis",
                        "host": "localhost",
                        "port": 6379,
                        "timeout": 10
                    }
                }
            ],
            "cloud": [
                {
                    "name": "AWS S3",
                    "target": {
                        "provider": "aws",
                        "service": "s3",
                        "region": "us-east-1"
                    }
                },
                {
                    "name": "AWS RDS",
                    "target": {
                        "provider": "aws",
                        "service": "rds",
                        "region": "us-east-1"
                    }
                },
                {
                    "name": "GCP Cloud Storage",
                    "target": {
                        "provider": "gcp",
                        "service": "storage",
                        "region": "us-central1"
                    }
                }
            ],
            "code": [
                {
                    "name": "Pytest Runner",
                    "target": {
                        "type": "pytest",
                        "path": "tests/",
                        "pattern": "test_*.py"
                    }
                }
            ],
            "business": [
                {
                    "name": "Login Test",
                    "target": {
                        "type": "playwright",
                        "test_file": "tests/test_login.py",
                        "test_name": "test_login_flow"
                    }
                }
            ]
        }

    def create_default_templates(self, layer: str) -> int:
        """デフォルトテンプレートを作成"""
        default_templates = self.get_default_templates()

        if layer not in default_templates:
            return 0

        created_count = 0
        for template_data in default_templates[layer]:
            name = template_data["name"]
            target = template_data["target"]

            if self.save_template(name, layer, target):
                created_count += 1

        return created_count
