from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from dj_lead_analysis_mcp.erp.auth import require_config

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"

# 第三方开放接口路径（需运营 SubMenu 注册；bean 按 entity+Service 解析）
LIST_LEADS_API = "projectm/projectCustomer/listData"
LIST_FOLLOWS_API = "projectm/pmCustomerFollow/listData"

DEFAULT_BASE_URL = "https://www.dingjianyun.com/dingjianerp/"
DEFAULT_DATE_TYPE = "createDate"
DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 300
MAX_FOLLOW_ENRICH = 80

load_dotenv(ENV_FILE)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    erp_base_url: str = Field(default=DEFAULT_BASE_URL, alias="ERP_BASE_URL")
    erp_secret: str = Field(alias="ERP_SECRET")
    erp_cu_id: str = Field(alias="ERP_CU_ID")
    erp_user_id: str = Field(alias="ERP_USER_ID")
    erp_dc: str = Field(alias="ERP_DC")
    erp_auth_mode: str = Field(
        default="personKey",
        alias="ERP_AUTH_MODE",
        description="tenant=加盟客户密钥；personKey=人员 API 密钥（鼎尖集团 DJSF 常用）",
    )
    erp_timeout_seconds: int = Field(default=60, alias="ERP_TIMEOUT_SECONDS")

    lead_list_api: str = Field(default=LIST_LEADS_API, alias="DJ_LEAD_LIST_API")
    lead_follow_api: str = Field(default=LIST_FOLLOWS_API, alias="DJ_LEAD_FOLLOW_API")

    @property
    def base_url(self) -> str:
        return self.erp_base_url.rstrip("/") + "/"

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
