from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from dj_website_qa_mcp.erp.auth import require_config

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"

# 官网「客户问答」栏目默认 ID（可被环境变量覆盖）
DEFAULT_PROGRAMA_ITEM_ID = "fa910000-0000-4000-8000-000000000001"
SAVE_API_PATH = "projectm/projectmDataItem/save"
LIST_API_PATH = "projectm/projectmDataItem/listData"
# 列表接口里已发布条目多为 status=2（与保存时 status=1 不同）
DEFAULT_LIST_STATUS = "2"
DEFAULT_LIST_TREE_TYPE = "MULTIPLEDATA"
DEFAULT_LIST_LANGUAGE = "Chinese"
DEFAULT_STATICIZE_URL = (
    "https://www.dingjiansoft.com/staticHtmlNew?scope=khwd&type=website"
)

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
    dj_website_programa_item_id: str = Field(
        default=DEFAULT_PROGRAMA_ITEM_ID,
        alias="DJ_WEBSITE_PROGRAMA_ITEM_ID",
        description="官网客户问答栏目 programaItem.id",
    )
    dj_website_staticize_url: str = Field(
        default=DEFAULT_STATICIZE_URL,
        alias="DJ_WEBSITE_STATICIZE_URL",
        description="客户问答静态化触发地址",
    )
    dj_website_staticize_timeout_seconds: int = Field(
        default=120,
        alias="DJ_WEBSITE_STATICIZE_TIMEOUT_SECONDS",
        description="静态化请求超时（秒）",
    )
    dj_website_auto_staticize: bool = Field(
        default=True,
        alias="DJ_WEBSITE_AUTO_STATICIZE",
        description="发布保存成功后是否自动触发静态化",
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
