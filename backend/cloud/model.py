"""Shapes for contract C12 (the record every cloud collector produces)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Cloud = Literal["aws", "azure", "gcp"]
Kind = Literal["bedrock_agent", "lambda_ai", "sagemaker_endpoint", "azure_openai", "azure_ai_services", "azure_ml",
               "vertex_endpoint", "vertex_agent"]
Code = Literal["WILDCARD_ACTION", "ADMIN_ROLE", "DATA_WRITE", "SENSITIVE_DATA_ACCESS",
               "PUBLIC_EXPOSURE", "CROSS_ACCOUNT_TRUST", "PASSROLE", "SECRETS_ACCESS", "NO_OWNER_TAG"]


class Finding(BaseModel):
    code: Code
    severity: Literal["low", "medium", "high"]
    detail: str


class DataAccess(BaseModel):
    type: str                     # s3_bucket | dynamodb_table | storage_account | bigquery_dataset ...
    name: str
    access: Literal["read", "write"]
    sensitive: bool = False


class Permissions(BaseModel):
    actions: list[str] = Field(default_factory=list)
    admin: bool = False
    wildcard: bool = False


class AgentRecord(BaseModel):
    id: str
    cloud: Cloud
    account: str
    region: str
    name: str
    kind: Kind
    identity: str
    model: Optional[str] = None
    permissions: Permissions
    data_access: list[DataAccess] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    owner: Optional[str] = None
    last_seen: str
    risk: int = 1
    risk_reasons: list[str] = Field(default_factory=list)


class Grant(BaseModel):
    """One thing an agent's identity is allowed to do, in cloud-neutral words."""
    permission: str               # the original action / role name, e.g. "s3:*", "roles/editor"
    resource: str = "*"           # data store name, scope, or "*"
    effect: Literal["read", "write", "admin", "wildcard", "passrole", "secrets", "invoke", "other"]
    resource_type: str = "resource"


class RawAgent(BaseModel):
    """What a cloud module hands to analyze(): the agent plus its grants."""
    id: str
    cloud: Cloud
    account: str
    region: str
    name: str
    kind: Kind
    identity: str
    model: Optional[str] = None
    owner: Optional[str] = None
    last_seen: str
    grants: list[Grant] = Field(default_factory=list)
    trust_principals: list[str] = Field(default_factory=list)   # who may use this identity
    public: bool = False
    sensitive_stores: list[str] = Field(default_factory=list)   # data stores tagged sensitive
