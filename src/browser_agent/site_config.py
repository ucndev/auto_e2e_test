"""
サイト設定管理 - 認証情報の暗号化保存
"""
import os
import json
import base64
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from dotenv import load_dotenv

load_dotenv()


class AuthType(str, Enum):
    """認証タイプ"""
    NONE = "none"
    FORM_LOGIN = "form_login"
    BASIC = "basic"
    BEARER = "bearer"
    OAUTH = "oauth"
    COOKIE = "cookie"


@dataclass
class SiteCredential:
    """サイト認証情報"""
    auth_type: str
    username: Optional[str] = None
    password: Optional[str] = None
    token: Optional[str] = None
    login_url: Optional[str] = None
    username_selector: Optional[str] = None
    password_selector: Optional[str] = None
    submit_selector: Optional[str] = None
    success_indicator: Optional[str] = None  # ログイン成功を示すセレクタやURL


@dataclass
class SiteConfig:
    """サイト設定"""
    id: str
    name: str
    url: str
    auth_type: str = "none"
    test_hints: Optional[str] = None  # ユーザー指定のテスト観点
    enabled: bool = True
    last_tested: Optional[str] = None
    tags: List[str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = []


class EncryptionManager:
    """暗号化管理"""

    def __init__(self, master_key: Optional[str] = None):
        self.master_key = master_key or os.getenv("EXPLORER_MASTER_KEY")
        if not self.master_key:
            self.master_key = self._generate_default_key()

        self.fernet = self._create_fernet()

    def _generate_default_key(self) -> str:
        """デフォルトのマスターキーを生成（初回のみ）"""
        key_file = Path("storage/.master_key")
        if key_file.exists():
            return key_file.read_text().strip()

        key = Fernet.generate_key().decode()
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key_file.write_text(key)
        return key

    def _create_fernet(self) -> Fernet:
        """Fernetインスタンスを作成"""
        # マスターキーからPBKDF2で派生キーを生成
        salt = b"auto_e2e_test_salt"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(
            kdf.derive(self.master_key.encode())
        )
        return Fernet(key)

    def encrypt(self, data: str) -> str:
        """データを暗号化"""
        return self.fernet.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        """データを復号"""
        return self.fernet.decrypt(encrypted_data.encode()).decode()


class SiteConfigManager:
    """サイト設定管理"""

    def __init__(self, config_dir: str = "storage/explorer"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.sites_file = self.config_dir / "sites.json"
        self.secrets_file = self.config_dir / "secrets.enc"
        self.sessions_dir = Path("storage/playwright_sessions")
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

        self.encryption = EncryptionManager()

    def _load_sites(self) -> Dict[str, Dict]:
        """サイト設定を読み込み"""
        if not self.sites_file.exists():
            return {}

        with open(self.sites_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_sites(self, sites: Dict[str, Dict]) -> None:
        """サイト設定を保存"""
        with open(self.sites_file, "w", encoding="utf-8") as f:
            json.dump(sites, f, indent=2, ensure_ascii=False)

    def _load_secrets(self) -> Dict[str, Dict]:
        """認証情報を読み込み（復号）"""
        if not self.secrets_file.exists():
            return {}

        encrypted = self.secrets_file.read_text()
        if not encrypted:
            return {}

        decrypted = self.encryption.decrypt(encrypted)
        return json.loads(decrypted)

    def _save_secrets(self, secrets: Dict[str, Dict]) -> None:
        """認証情報を保存（暗号化）"""
        data = json.dumps(secrets, ensure_ascii=False)
        encrypted = self.encryption.encrypt(data)
        self.secrets_file.write_text(encrypted)

    def _generate_site_id(self, url: str) -> str:
        """URLからサイトIDを生成"""
        return hashlib.md5(url.encode()).hexdigest()[:12]

    def add_site(
        self,
        name: str,
        url: str,
        auth_type: str = "none",
        credential: Optional[Dict] = None,
        test_hints: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> SiteConfig:
        """サイトを追加"""
        site_id = self._generate_site_id(url)

        sites = self._load_sites()

        # 重複チェック
        for existing_id, existing_site in sites.items():
            if existing_site.get("url") == url:
                raise ValueError(f"URL '{url}' は既に登録されています (ID: {existing_id})")

        site = SiteConfig(
            id=site_id,
            name=name,
            url=url,
            auth_type=auth_type,
            test_hints=test_hints,
            tags=tags or [],
        )

        sites[site_id] = asdict(site)
        self._save_sites(sites)

        # 認証情報がある場合は暗号化保存
        if credential and auth_type != "none":
            secrets = self._load_secrets()
            secrets[site_id] = credential
            self._save_secrets(secrets)

        return site

    def update_site(
        self,
        site_id: str,
        name: Optional[str] = None,
        url: Optional[str] = None,
        auth_type: Optional[str] = None,
        credential: Optional[Dict] = None,
        test_hints: Optional[str] = None,
        enabled: Optional[bool] = None,
        tags: Optional[List[str]] = None,
    ) -> SiteConfig:
        """サイト設定を更新"""
        sites = self._load_sites()

        if site_id not in sites:
            raise ValueError(f"サイトID '{site_id}' が見つかりません")

        site_data = sites[site_id]

        if name is not None:
            site_data["name"] = name
        if url is not None:
            site_data["url"] = url
        if auth_type is not None:
            site_data["auth_type"] = auth_type
        if test_hints is not None:
            site_data["test_hints"] = test_hints
        if enabled is not None:
            site_data["enabled"] = enabled
        if tags is not None:
            site_data["tags"] = tags

        sites[site_id] = site_data
        self._save_sites(sites)

        # 認証情報の更新
        if credential is not None:
            secrets = self._load_secrets()
            if credential:
                secrets[site_id] = credential
            elif site_id in secrets:
                del secrets[site_id]
            self._save_secrets(secrets)

        return SiteConfig(**site_data)

    def delete_site(self, site_id: str) -> bool:
        """サイトを削除"""
        sites = self._load_sites()

        if site_id not in sites:
            return False

        del sites[site_id]
        self._save_sites(sites)

        # 認証情報も削除
        secrets = self._load_secrets()
        if site_id in secrets:
            del secrets[site_id]
            self._save_secrets(secrets)

        # セッションファイルも削除
        session_file = self.sessions_dir / f"{site_id}.json"
        if session_file.exists():
            session_file.unlink()

        return True

    def get_site(self, site_id: str) -> Optional[SiteConfig]:
        """サイト設定を取得"""
        sites = self._load_sites()

        if site_id not in sites:
            return None

        return SiteConfig(**sites[site_id])

    def get_site_by_url(self, url: str) -> Optional[SiteConfig]:
        """URLからサイト設定を取得"""
        site_id = self._generate_site_id(url)
        return self.get_site(site_id)

    def get_credential(self, site_id: str) -> Optional[SiteCredential]:
        """認証情報を取得"""
        secrets = self._load_secrets()

        if site_id not in secrets:
            return None

        return SiteCredential(**secrets[site_id])

    def list_sites(self, enabled_only: bool = False) -> List[SiteConfig]:
        """サイト一覧を取得"""
        sites = self._load_sites()

        result = []
        for site_data in sites.values():
            site = SiteConfig(**site_data)
            if enabled_only and not site.enabled:
                continue
            result.append(site)

        return result

    def get_session_path(self, site_id: str) -> Path:
        """Playwright storageStateのパスを取得"""
        return self.sessions_dir / f"{site_id}.json"

    def has_valid_session(self, site_id: str) -> bool:
        """有効なセッションがあるか確認"""
        session_path = self.get_session_path(site_id)
        if not session_path.exists():
            return False

        # セッションファイルの存在確認（詳細な有効期限チェックは今後拡張）
        return True

    def save_session(self, site_id: str, storage_state: Dict) -> None:
        """Playwrightセッションを保存"""
        session_path = self.get_session_path(site_id)
        with open(session_path, "w", encoding="utf-8") as f:
            json.dump(storage_state, f, indent=2)

    def load_session(self, site_id: str) -> Optional[Dict]:
        """Playwrightセッションを読み込み"""
        session_path = self.get_session_path(site_id)
        if not session_path.exists():
            return None

        with open(session_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def update_last_tested(self, site_id: str) -> None:
        """最終テスト日時を更新"""
        from datetime import datetime

        sites = self._load_sites()

        if site_id in sites:
            sites[site_id]["last_tested"] = datetime.now().isoformat()
            self._save_sites(sites)

    def export_config(self, include_secrets: bool = False) -> Dict:
        """設定をエクスポート（デバッグ・バックアップ用）"""
        sites = self._load_sites()

        export_data = {"sites": sites}

        if include_secrets:
            # 認証情報はマスク
            secrets = self._load_secrets()
            masked_secrets = {}
            for site_id, cred in secrets.items():
                masked = {}
                for key, value in cred.items():
                    if key in ["password", "token"]:
                        masked[key] = "***MASKED***"
                    else:
                        masked[key] = value
                masked_secrets[site_id] = masked
            export_data["credentials"] = masked_secrets

        return export_data
