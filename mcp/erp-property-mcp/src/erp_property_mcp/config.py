from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from erp_property_mcp.erp.auth import require_config

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"
DATA_DIR = PACKAGE_ROOT / "data"
DB_PATH = DATA_DIR / "listings.db"

LISTING_SCOPE_SALE = "sale"
LISTING_SCOPE_DEAL = "deal"
LISTING_TYPE_FILTER = "'SALE','RENT_SALE'"
DEAL_LISTING_TYPES = "COMSOLD"
DEFAULT_PAGE_SIZE = 100
DEAL_PAGE_SIZE = 200
DEAL_HISTORY_YEARS = 3
# 同步卡在 running 超过该秒数视为超时，允许重新拉取
SYNC_RUNNING_STALE_SECONDS = 600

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


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
