from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func
from src.storage.db import Base


class MonitorResult(Base):
    __tablename__ = "monitor_results"

    id = Column(Integer, primary_key=True, index=True)
    layer = Column(String(20), nullable=False, index=True)
    target = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, index=True)
    error_message = Column(Text, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class TestRun(Base):
    __tablename__ = "test_runs"

    id = Column(Integer, primary_key=True, index=True)
    test_name = Column(String(255), nullable=False)
    test_type = Column(String(50), nullable=False, index=True)
    result = Column(String(20), nullable=False, index=True)
    log = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    screenshot_path = Column(String(500), nullable=True)
    execution_time_ms = Column(Integer, nullable=True)
    monitor_result_id = Column(Integer, ForeignKey("monitor_results.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    layer = Column(String(20), nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    root_cause = Column(Text, nullable=True)
    resolution = Column(Text, nullable=True)
    monitor_result_id = Column(Integer, ForeignKey("monitor_results.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class GeneratedTest(Base):
    __tablename__ = "generated_tests"

    id = Column(Integer, primary_key=True, index=True)
    test_name = Column(String(255), nullable=False, unique=True)
    test_code = Column(Text, nullable=False)
    prompt = Column(Text, nullable=False)
    llm_model = Column(String(50), nullable=False)
    monitor_result_id = Column(Integer, ForeignKey("monitor_results.id"), nullable=True, index=True)
    test_run_id = Column(Integer, ForeignKey("test_runs.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class ScenarioMonitorRun(Base):
    """シナリオ監視実行履歴"""
    __tablename__ = "scenario_monitor_runs"

    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(String(100), nullable=False, index=True)
    site_url = Column(String(500), nullable=False)
    site_name = Column(String(255), nullable=False)
    execution_mode = Column(String(20), nullable=False)  # explore/defined/hybrid
    granularity = Column(String(20), nullable=False)  # quick/detailed
    llm_model = Column(String(100), nullable=False)
    login_attempted = Column(Integer, default=0)  # 0=no, 1=yes
    login_success = Column(Integer, nullable=True)  # 0=fail, 1=success, null=not attempted
    login_error = Column(Text, nullable=True)
    total_scenarios = Column(Integer, default=0)
    passed_scenarios = Column(Integer, default=0)
    failed_scenarios = Column(Integer, default=0)
    total_duration_seconds = Column(Integer, default=0)
    summary = Column(Text, nullable=True)
    report_json = Column(JSON, nullable=True)  # 完全なレポートをJSON保存
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class ScenarioExecutionResult(Base):
    """シナリオ個別の実行結果"""
    __tablename__ = "scenario_execution_results"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("scenario_monitor_runs.id"), nullable=False, index=True)
    scenario_id = Column(String(100), nullable=False, index=True)
    scenario_name = Column(String(255), nullable=False)
    success = Column(Integer, nullable=False)  # 0=fail, 1=success
    total_steps = Column(Integer, default=0)
    passed_steps = Column(Integer, default=0)
    failed_steps = Column(Integer, default=0)
    duration_seconds = Column(Integer, default=0)
    error_summary = Column(Text, nullable=True)
    is_new_discovery = Column(Integer, default=0)  # 探索で発見されたシナリオか
    steps_json = Column(JSON, nullable=True)  # ステップ詳細
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
