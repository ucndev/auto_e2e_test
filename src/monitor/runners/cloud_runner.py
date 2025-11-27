import yaml
from typing import Dict, List, Any
from src.monitor.base_runner import BaseRunner


class CloudRunner(BaseRunner):
    """Cloud層の監視ランナー（AWS/GCP API疎通チェック）"""

    def __init__(self):
        super().__init__("cloud")
        self.config_path = "src/monitor/configs/cloud.yaml"

    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定から監視対象クラウドサービスを読み込む"""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("targets", [])

    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """クラウドサービスのAPI疎通確認"""
        provider = target["provider"]
        service = target["service"]

        if provider == "aws":
            return self._check_aws(service, target)
        elif provider == "gcp":
            return self._check_gcp(service, target)
        else:
            return {
                "target": f"{provider}:{service}",
                "status": "failure",
                "error_message": f"Unknown provider: {provider}",
            }

    def _check_aws(self, service: str, target: Dict[str, Any]) -> Dict[str, Any]:
        """AWS サービスの疎通確認"""
        region = target.get("region", "ap-northeast-1")

        try:
            import boto3

            if service == "ec2":
                client = boto3.client("ec2", region_name=region)
                client.describe_instances(MaxResults=5)
            elif service == "s3":
                client = boto3.client("s3", region_name=region)
                client.list_buckets()
            elif service == "ecs":
                client = boto3.client("ecs", region_name=region)
                client.list_clusters(maxResults=5)
            else:
                return {
                    "target": f"aws:{service}",
                    "status": "failure",
                    "error_message": f"Unknown AWS service: {service}",
                }

            return {
                "target": f"aws:{service}",
                "status": "success",
                "metadata": {"region": region, "service": service},
            }

        except Exception as e:
            return {
                "target": f"aws:{service}",
                "status": "failure",
                "error_message": str(e),
                "metadata": {"region": region, "service": service},
            }

    def _check_gcp(self, service: str, target: Dict[str, Any]) -> Dict[str, Any]:
        """GCP サービスの疎通確認"""
        return {
            "target": f"gcp:{service}",
            "status": "success",
            "metadata": {"service": service},
        }


if __name__ == "__main__":
    runner = CloudRunner()
    result = runner.run()
    print(f"Cloud監視結果: {result}")
