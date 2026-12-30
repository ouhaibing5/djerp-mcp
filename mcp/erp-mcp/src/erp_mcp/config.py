from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from erp_mcp.erp.auth import require_config
from erp_mcp.transport import get_request_headers

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"
DATA_DIR = PACKAGE_ROOT / "data"
DB_PATH = DATA_DIR / "listings.db"

CHECK_RECORD_LIST_API = "basedata/phoneManager/getCheckRecordListData"
GET_CONDITION_API = "settlement/integralDetail/getIntegralConditon"
COUNT_DATA_API = "settlement/integralDetail/integralCountData"
PERSON_PICKER_API = "basedata/person/dataPickerData"
COLUMN_BY_DATE = "INTEGRALDATE"
COLUMN_BY_JOBSET = "INTEGRALJOBSET"

LISTING_SCOPE_SALE = "sale"
LISTING_SCOPE_DEAL = "deal"
LISTING_TYPE_FILTER = "'SALE','RENT_SALE'"
DEAL_LISTING_TYPES = "COMSOLD"
DEFAULT_PAGE_SIZE = 100
DEAL_PAGE_SIZE = 200
DEAL_HISTORY_YEARS = 3
SYNC_RUNNING_STALE_SECONDS = 600
DEFAULT_CACHE_KEEP_DAYS = 2
DEFAULT_CACHE_CLEAN_INTERVAL_SECONDS = 3600

load_dotenv(ENV_FILE)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    erp_base_url: str = Field(alias="ERP_BASE_URL")
    erp_secret: str = Field(alias="ERP_SECRET")
    erp_cu_id: str = Field(alias="ERP_CU_ID")
    erp_user_id: str = Field(alias="ERP_USER_ID")
    erp_dc: str = Field(alias="ERP_DC")
    erp_client_id: str = Field(default="", alias="ERP_CLIENT_ID")
    erp_timeout_seconds: int = Field(default=60, alias="ERP_TIMEOUT_SECONDS")
    erp_page_delay_seconds: float = Field(default=0.2, alias="ERP_PAGE_DELAY_SECONDS")
    erp_building_room_display: str = Field(
        default="mask",
        alias="ERP_BUILDING_ROOM_DISPLAY",
        description="楼栋房号展示：mask=脱敏（默认），show=显示",
    )
    erp_image_cdn_base: str = Field(
        default="https://imgcdn3.dingjianyun.com/images/",
        alias="ERP_IMAGE_CDN_BASE",
        description="房源图片相对路径拼接 CDN 前缀",
    )
    cache_keep_days: int = Field(default=DEFAULT_CACHE_KEEP_DAYS, alias="CACHE_KEEP_DAYS")

    @property
    def base_url(self) -> str:
        return self.erp_base_url.rstrip("/") + "/"

    @property
    def scope_key(self) -> str:
        return self.erp_cu_id

    def validate_credentials(self) -> None:
        require_config(
            {
                "ERP_SECRET": self.erp_secret,
                "ERP_CU_ID": self.erp_cu_id,
                "ERP_USER_ID": self.erp_user_id,
                "ERP_DC": self.erp_dc,
            },
            [
                "ERP_SECRET",
                "ERP_CU_ID",
                "ERP_USER_ID",
                "ERP_DC",
            ],
        )


_HEADER_KEYS = {
    "ERP_BASE_URL": "x-erp-base-url",
    "ERP_SECRET": "x-erp-secret",
    "ERP_CU_ID": "x-erp-cu-id",
    "ERP_USER_ID": "x-erp-user-id",
    "ERP_DC": "x-erp-dc",
}
_OPTIONAL_HEADER_KEYS = {
    "ERP_CLIENT_ID": "x-erp-client-id",
}


def cache_keep_days() -> int:
    import os

    try:
        value = int(os.getenv("CACHE_KEEP_DAYS") or DEFAULT_CACHE_KEEP_DAYS)
    except (TypeError, ValueError):
        value = DEFAULT_CACHE_KEEP_DAYS
    return max(value, 1)


def cache_clean_interval_seconds() -> int:
    import os

    try:
        value = int(
            os.getenv("CACHE_CLEAN_INTERVAL_SECONDS")
            or DEFAULT_CACHE_CLEAN_INTERVAL_SECONDS
        )
    except (TypeError, ValueError):
        value = DEFAULT_CACHE_CLEAN_INTERVAL_SECONDS
    return max(value, 60)


def get_settings() -> Settings:
    headers = get_request_headers() or {}
    overrides = {
        env_key: (headers.get(header_key) or "").strip()
        for env_key, header_key in _HEADER_KEYS.items()
    }
    if any(overrides.values()):
        missing = [key for key, value in overrides.items() if not value]
        if missing:
            raise ValueError("请求头缺少 ERP 凭证: " + ", ".join(missing))
        client_id = (headers.get(_OPTIONAL_HEADER_KEYS["ERP_CLIENT_ID"]) or "").strip()
        return Settings(
            ERP_BASE_URL=overrides["ERP_BASE_URL"],
            ERP_SECRET=overrides["ERP_SECRET"],
            ERP_CU_ID=overrides["ERP_CU_ID"],
            ERP_USER_ID=overrides["ERP_USER_ID"],
            ERP_DC=overrides["ERP_DC"],
            ERP_CLIENT_ID=client_id,
        )
    return Settings()  # type: ignore[call-arg]
