from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from src.storage.models import (
    MonitorResult,
    TestRun,
    Incident,
    GeneratedTest,
    ScenarioMonitorRun,
    ScenarioExecutionResult,
)


class MonitorResultRepository:
    """監視結果のデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        layer: str,
        target: str,
        status: str,
        error_message: Optional[str] = None,
        response_time_ms: Optional[int] = None,
        metadata: Optional[dict] = None,
    ) -> MonitorResult:
        """監視結果を保存"""
        result = MonitorResult(
            layer=layer,
            target=target,
            status=status,
            error_message=error_message,
            response_time_ms=response_time_ms,
            metadata_json=metadata,
        )
        session.add(result)
        session.flush()
        return result

    @staticmethod
    def get_recent_failures(session: Session, layer: str, limit: int = 10) -> List[MonitorResult]:
        """指定層の最近の失敗結果を取得"""
        return (
            session.query(MonitorResult)
            .filter(MonitorResult.layer == layer, MonitorResult.status == "failure")
            .order_by(MonitorResult.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_recent(session: Session, limit: int = 100) -> List[MonitorResult]:
        """最近の監視結果を取得"""
        return (
            session.query(MonitorResult)
            .order_by(MonitorResult.created_at.desc())
            .limit(limit)
            .all()
        )


class TestRunRepository:
    """テスト実行結果のデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        test_name: str,
        test_type: str,
        result: str,
        log: Optional[str] = None,
        error_message: Optional[str] = None,
        screenshot_path: Optional[str] = None,
        execution_time_ms: Optional[int] = None,
        monitor_result_id: Optional[int] = None,
    ) -> TestRun:
        """テスト実行結果を保存"""
        test_run = TestRun(
            test_name=test_name,
            test_type=test_type,
            result=result,
            log=log,
            error_message=error_message,
            screenshot_path=screenshot_path,
            execution_time_ms=execution_time_ms,
            monitor_result_id=monitor_result_id,
        )
        session.add(test_run)
        session.flush()
        return test_run

    @staticmethod
    def get_by_monitor_result(session: Session, monitor_result_id: int) -> List[TestRun]:
        """監視結果に関連するテスト実行結果を取得"""
        return (
            session.query(TestRun)
            .filter(TestRun.monitor_result_id == monitor_result_id)
            .order_by(TestRun.created_at.desc())
            .all()
        )


class IncidentRepository:
    """インシデントのデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        title: str,
        description: str,
        layer: str,
        severity: str,
        monitor_result_id: Optional[int] = None,
        root_cause: Optional[str] = None,
        resolution: Optional[str] = None,
    ) -> Incident:
        """インシデントを保存"""
        incident = Incident(
            title=title,
            description=description,
            layer=layer,
            severity=severity,
            monitor_result_id=monitor_result_id,
            root_cause=root_cause,
            resolution=resolution,
        )
        session.add(incident)
        session.flush()
        return incident

    @staticmethod
    def get_by_layer(session: Session, layer: str, limit: int = 20) -> List[Incident]:
        """指定層のインシデントを取得"""
        return (
            session.query(Incident)
            .filter(Incident.layer == layer)
            .order_by(Incident.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def resolve(session: Session, incident_id: int, resolution: str) -> Incident:
        """インシデントを解決済みにする"""
        incident = session.query(Incident).filter(Incident.id == incident_id).first()
        if incident:
            incident.resolution = resolution
            incident.resolved_at = datetime.utcnow()
            session.flush()
        return incident


class GeneratedTestRepository:
    """生成されたテストのデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        test_name: str,
        test_code: str,
        prompt: str,
        llm_model: str,
        monitor_result_id: Optional[int] = None,
    ) -> GeneratedTest:
        """生成されたテストを保存"""
        generated_test = GeneratedTest(
            test_name=test_name,
            test_code=test_code,
            prompt=prompt,
            llm_model=llm_model,
            monitor_result_id=monitor_result_id,
        )
        session.add(generated_test)
        session.flush()
        return generated_test

    @staticmethod
    def get_by_name(session: Session, test_name: str) -> Optional[GeneratedTest]:
        """テスト名で生成テストを取得"""
        return session.query(GeneratedTest).filter(GeneratedTest.test_name == test_name).first()


class ScenarioMonitorRunRepository:
    """シナリオ監視実行履歴のデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        site_id: str,
        site_url: str,
        site_name: str,
        execution_mode: str,
        granularity: str,
        llm_model: str,
        login_attempted: bool = False,
        login_success: Optional[bool] = None,
        login_error: Optional[str] = None,
        total_scenarios: int = 0,
        passed_scenarios: int = 0,
        failed_scenarios: int = 0,
        total_duration_seconds: int = 0,
        summary: Optional[str] = None,
        report_json: Optional[Dict[str, Any]] = None,
    ) -> ScenarioMonitorRun:
        """シナリオ監視実行履歴を保存"""
        run = ScenarioMonitorRun(
            site_id=site_id,
            site_url=site_url,
            site_name=site_name,
            execution_mode=execution_mode,
            granularity=granularity,
            llm_model=llm_model,
            login_attempted=1 if login_attempted else 0,
            login_success=1 if login_success else (0 if login_success is False else None),
            login_error=login_error,
            total_scenarios=total_scenarios,
            passed_scenarios=passed_scenarios,
            failed_scenarios=failed_scenarios,
            total_duration_seconds=total_duration_seconds,
            summary=summary,
            report_json=report_json,
        )
        session.add(run)
        session.flush()
        return run

    @staticmethod
    def get_recent_by_site(
        session: Session,
        site_id: str,
        limit: int = 10,
    ) -> List[ScenarioMonitorRun]:
        """サイトの最近の実行履歴を取得"""
        return (
            session.query(ScenarioMonitorRun)
            .filter(ScenarioMonitorRun.site_id == site_id)
            .order_by(ScenarioMonitorRun.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_recent(session: Session, limit: int = 50) -> List[ScenarioMonitorRun]:
        """最近の実行履歴を取得"""
        return (
            session.query(ScenarioMonitorRun)
            .order_by(ScenarioMonitorRun.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_by_id(session: Session, run_id: int) -> Optional[ScenarioMonitorRun]:
        """IDで実行履歴を取得"""
        return session.query(ScenarioMonitorRun).filter(ScenarioMonitorRun.id == run_id).first()


class ScenarioExecutionResultRepository:
    """シナリオ個別実行結果のデータアクセス層"""

    @staticmethod
    def create(
        session: Session,
        run_id: int,
        scenario_id: str,
        scenario_name: str,
        success: bool,
        total_steps: int = 0,
        passed_steps: int = 0,
        failed_steps: int = 0,
        duration_seconds: int = 0,
        error_summary: Optional[str] = None,
        is_new_discovery: bool = False,
        steps_json: Optional[List[Dict[str, Any]]] = None,
    ) -> ScenarioExecutionResult:
        """シナリオ実行結果を保存"""
        result = ScenarioExecutionResult(
            run_id=run_id,
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            success=1 if success else 0,
            total_steps=total_steps,
            passed_steps=passed_steps,
            failed_steps=failed_steps,
            duration_seconds=duration_seconds,
            error_summary=error_summary,
            is_new_discovery=1 if is_new_discovery else 0,
            steps_json=steps_json,
        )
        session.add(result)
        session.flush()
        return result

    @staticmethod
    def get_by_run(session: Session, run_id: int) -> List[ScenarioExecutionResult]:
        """実行IDでシナリオ結果を取得"""
        return (
            session.query(ScenarioExecutionResult)
            .filter(ScenarioExecutionResult.run_id == run_id)
            .order_by(ScenarioExecutionResult.id)
            .all()
        )

    @staticmethod
    def get_recent_by_scenario(
        session: Session,
        scenario_id: str,
        limit: int = 10,
    ) -> List[ScenarioExecutionResult]:
        """シナリオIDで最近の結果を取得"""
        return (
            session.query(ScenarioExecutionResult)
            .filter(ScenarioExecutionResult.scenario_id == scenario_id)
            .order_by(ScenarioExecutionResult.created_at.desc())
            .limit(limit)
            .all()
        )
