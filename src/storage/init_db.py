from src.storage.db import init_db

if __name__ == "__main__":
    print("データベースを初期化しています...")
    init_db()
    print("データベースの初期化が完了しました。")
