from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from bdt_slow_sql_mcp.erp.auth import require_config

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"

# 第三方 InfoAPI 三段路径（对齐 rdsSlowSqlService#moduleSqlList；页面仍为 projectm/monitor/rds/moduleSqlList）
MODULE_SQL_LIST_API = "projectm/rdsSlowSql/moduleSqlList"

# 八达通默认 RDS 实例（与后端 downloadTodaySlowSql 硬编码一致）
DEFAULT_BDT_RDS_ID = "pc-wz9hxihhigk2erpqp"

DEFAULT_BASE_URL = "https://www.dingjianyun.com/dingjianerp/"
DEFAULT_PAGE_SIZE = 30
MAX_PAGE_SIZE = 200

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

    # InfoAPI 开放接口默认 JSON（与 dj-lead-analysis 一致）
    erp_body_format: str = Field(
        default="json",
        alias="ERP_BODY_FORMAT",
        description="json=JSON body（推荐）；form=urlencoded",
    )

    default_rds_id: str = Field(default=DEFAULT_BDT_RDS_ID, alias="BDT_RDS_ID")
    module_sql_list_api: str = Field(
        default=MODULE_SQL_LIST_API, alias="BDT_MODULE_SQL_LIST_API"
    )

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
