import yaml
from typing import Dict, List, Any
from src.monitor.base_runner import BaseRunner


class ServiceRunner(BaseRunner):
    """Service層の監視ランナー（ECS/EC2/RDS ヘルスチェック）"""

    def __init__(self):
        super().__init__("service")
        self.config_path = "src/monitor/configs/service.yaml"

    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定から監視対象サービスを読み込む"""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("targets", [])

    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """サービスのヘルスチェック"""
        service_type = target["type"]

        if service_type == "ecs":
            return self._check_ecs(target)
        elif service_type == "ec2":
            return self._check_ec2(target)
        elif service_type == "rds":
            return self._check_rds(target)
        else:
            return {
                "target": f"{service_type}:{target.get('name', 'unknown')}",
                "status": "failure",
                "error_message": f"Unknown service type: {service_type}",
            }

    def _check_ecs(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """ECS サービスのヘルスチェック"""
        cluster = target["cluster"]
        service = target["service"]
        region = target.get("region", "ap-northeast-1")

        try:
            import boto3

            client = boto3.client("ecs", region_name=region)
            response = client.describe_services(cluster=cluster, services=[service])

            if response["services"]:
                svc = response["services"][0]
                running_count = svc["runningCount"]
                desired_count = svc["desiredCount"]

                if running_count >= desired_count:
                    return {
                        "target": f"ecs:{cluster}/{service}",
                        "status": "success",
                        "metadata": {
                            "running_count": running_count,
                            "desired_count": desired_count,
                        },
                    }
                else:
                    return {
                        "target": f"ecs:{cluster}/{service}",
                        "status": "failure",
                        "error_message": f"Running: {running_count}, Desired: {desired_count}",
                        "metadata": {
                            "running_count": running_count,
                            "desired_count": desired_count,
                        },
                    }
            else:
                return {
                    "target": f"ecs:{cluster}/{service}",
                    "status": "failure",
                    "error_message": "Service not found",
                }

        except Exception as e:
            return {
                "target": f"ecs:{cluster}/{service}",
                "status": "failure",
                "error_message": str(e),
            }

    def _check_ec2(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """EC2 インスタンスのヘルスチェック"""
        instance_id = target["instance_id"]
        region = target.get("region", "ap-northeast-1")

        try:
            import boto3

            client = boto3.client("ec2", region_name=region)
            response = client.describe_instance_status(InstanceIds=[instance_id])

            if response["InstanceStatuses"]:
                status = response["InstanceStatuses"][0]
                instance_state = status["InstanceState"]["Name"]
                system_status = status["SystemStatus"]["Status"]

                if instance_state == "running" and system_status == "ok":
                    return {
                        "target": f"ec2:{instance_id}",
                        "status": "success",
                        "metadata": {
                            "instance_state": instance_state,
                            "system_status": system_status,
                        },
                    }
                else:
                    return {
                        "target": f"ec2:{instance_id}",
                        "status": "failure",
                        "error_message": f"State: {instance_state}, System: {system_status}",
                        "metadata": {
                            "instance_state": instance_state,
                            "system_status": system_status,
                        },
                    }
            else:
                return {
                    "target": f"ec2:{instance_id}",
                    "status": "failure",
                    "error_message": "Instance not found or not running",
                }

        except Exception as e:
            return {
                "target": f"ec2:{instance_id}",
                "status": "failure",
                "error_message": str(e),
            }

    def _check_rds(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """RDS インスタンスのヘルスチェック"""
        db_instance = target["db_instance"]
        region = target.get("region", "ap-northeast-1")

        try:
            import boto3

            client = boto3.client("rds", region_name=region)
            response = client.describe_db_instances(DBInstanceIdentifier=db_instance)

            if response["DBInstances"]:
                db = response["DBInstances"][0]
                status = db["DBInstanceStatus"]

                if status == "available":
                    return {
                        "target": f"rds:{db_instance}",
                        "status": "success",
                        "metadata": {"db_status": status},
                    }
                else:
                    return {
                        "target": f"rds:{db_instance}",
                        "status": "failure",
                        "error_message": f"DB status: {status}",
                        "metadata": {"db_status": status},
                    }
            else:
                return {
                    "target": f"rds:{db_instance}",
                    "status": "failure",
                    "error_message": "DB instance not found",
                }

        except Exception as e:
            return {
                "target": f"rds:{db_instance}",
                "status": "failure",
                "error_message": str(e),
            }


if __name__ == "__main__":
    runner = ServiceRunner()
    result = runner.run()
    print(f"Service監視結果: {result}")
