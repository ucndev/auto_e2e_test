import pytest
import time
from src.storage.db import init_db, get_db_session
from src.storage.repositories import MonitorResultRepository
from src.monitor.runners.network_runner import NetworkRunner


@pytest.fixture(scope="module")
def setup_perf():
    init_db()
    yield


def test_monitoring_performance(setup_perf):
    """
    監視実行のパフォーマンステスト

    検証項目:
    - 1回の監視実行が適切な時間内に完了する
    - データベース保存が遅延しない
    """
    runner = NetworkRunner()

    start_time = time.time()
    result = runner.run()
    elapsed_time = time.time() - start_time

    # 監視実行が30秒以内に完了することを確認
    assert elapsed_time < 30, f"Monitoring took too long: {elapsed_time:.2f}s"

    print(f"\n監視実行時間: {elapsed_time:.2f}秒")
    print(f"監視対象数: {result['total']}")
    if result['total'] > 0:
        print(f"平均処理時間: {elapsed_time / result['total']:.2f}秒/対象")


def test_database_write_performance(setup_perf):
    """
    データベース書き込みパフォーマンステスト

    検証項目:
    - 100件の監視結果を保存する時間を計測
    """
    num_records = 100

    start_time = time.time()

    with get_db_session() as session:
        for i in range(num_records):
            MonitorResultRepository.create(
                session=session,
                layer="network",
                target=f"https://test{i}.example.com",
                status="success" if i % 2 == 0 else "failure",
                response_time_ms=100 + i,
            )

    elapsed_time = time.time() - start_time

    # 100件の書き込みが5秒以内に完了することを確認
    assert elapsed_time < 5, f"Database write too slow: {elapsed_time:.2f}s for {num_records} records"

    print(f"\n{num_records}件のDB書き込み時間: {elapsed_time:.2f}秒")
    print(f"平均書き込み時間: {(elapsed_time / num_records) * 1000:.2f}ms/件")


def test_database_read_performance(setup_perf):
    """
    データベース読み込みパフォーマンステスト

    検証項目:
    - 大量のレコードを読み込む時間を計測
    """
    with get_db_session() as session:
        start_time = time.time()

        # 最新100件を取得
        results = MonitorResultRepository.get_recent(session, limit=100)

        elapsed_time = time.time() - start_time

        # 読み込みが1秒以内に完了することを確認
        assert elapsed_time < 1, f"Database read too slow: {elapsed_time:.2f}s"

        print(f"\n100件のDB読み込み時間: {elapsed_time:.2f}秒")
        print(f"取得件数: {len(results)}件")
