from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from erp_mcp.erp.auth import require_config
from erp_mcp.transport import get_request_headers

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PACKAGE_ROOT / ".env"

CHECK_RECORD_LIST_API = "basedata/phoneManager/getCheckRecordListData"
GET_CONDITION_API = "settlement/integralDetail/getIntegralConditon"
COUNT_DATA_API = "settlement/integralDetail/integralCountData"
PERSON_PICKER_API = "basedata/person/dataPickerData"
COLUMN_BY_DATE = "INTEGRALDATE"
COLUMN_BY_JOBSET = "INTEGRALJOBSET"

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


_HEADER_KEYS = {
    "ERP_BASE_URL": "x-erp-base-url",
    "ERP_SECRET": "x-erp-secret",
    "ERP_CU_ID": "x-erp-cu-id",
    "ERP_USER_ID": "x-erp-user-id",
    "ERP_DC": "x-erp-dc",
}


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
        return Settings(
            ERP_BASE_URL=overrides["ERP_BASE_URL"],
            ERP_SECRET=overrides["ERP_SECRET"],
            ERP_CU_ID=overrides["ERP_CU_ID"],
            ERP_USER_ID=overrides["ERP_USER_ID"],
            ERP_DC=overrides["ERP_DC"],
        )
    return Settings()  # type: ignore[call-arg]
