"""Cloud-neutral architecture input."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Region = Literal[
    "ca-central",
    "ca-east",
    "us-east",
    "us-west",
    "eu-west",
    "eu-central",
    "ap-south",
    "ap-southeast",
]
Environment = Literal["dev", "prod"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class _Component(_Strict):
    id: str = Field(min_length=1)
    name: str | None = None


class _Compute(_Component):
    vcpu: float = Field(gt=0, description="vCPUs per instance")
    ram_gb: float = Field(gt=0, description="RAM per instance")
    instances: int = Field(default=1, ge=1)
    hours_per_month: float = Field(default=730, gt=0, le=730)
    ha: bool = False
    interruptible: bool = False
    avg_cpu_percent: float | None = Field(default=None, ge=0, le=100)


class WebComponent(_Compute):
    type: Literal["web"]
    hosting: Literal["app_service", "vm"] = "app_service"


class ApiComponent(_Compute):
    type: Literal["api"]
    hosting: Literal["app_service", "vm"] = "app_service"


class ContainerComponent(_Compute):
    """Kubernetes node pool. instances = node count, vcpu/ram_gb = per node."""

    type: Literal["container"]


class ServerlessComponent(_Component):
    type: Literal["serverless"]
    requests_per_month: int = Field(ge=0)
    avg_duration_ms: int = Field(gt=0)
    memory_mb: int = Field(default=512, ge=128)


class SqlDbComponent(_Component):
    type: Literal["sql_db"]
    engine: Literal["postgresql", "sqlserver"] = "postgresql"
    vcpu: float = Field(gt=0)
    ram_gb: float = Field(gt=0)
    storage_gb: float = Field(gt=0)
    ha: bool = False
    hours_per_month: float = Field(default=730, gt=0, le=730)


class NoSqlDbComponent(_Component):
    type: Literal["nosql_db"]
    storage_gb: float = Field(gt=0)
    read_ops_per_month: int = Field(ge=0)
    write_ops_per_month: int = Field(ge=0)
    ha: bool = False


class CacheComponent(_Component):
    type: Literal["cache"]
    memory_gb: float = Field(gt=0)
    ha: bool = False
    hours_per_month: float = Field(default=730, gt=0, le=730)


class QueueComponent(_Component):
    type: Literal["queue"]
    operations_per_month: int = Field(ge=0)


class ObjectStorageComponent(_Component):
    type: Literal["object_storage"]
    storage_gb: float = Field(gt=0)
    tier: Literal["hot", "cool", "archive"] = "hot"
    redundancy: Literal["local", "zone", "geo"] = "local"
    read_ops_per_month: int = Field(default=0, ge=0)
    write_ops_per_month: int = Field(default=0, ge=0)


class CdnComponent(_Component):
    type: Literal["cdn"]
    data_transfer_gb: float = Field(ge=0)
    requests_per_month: int = Field(default=0, ge=0)


class LoadBalancerComponent(_Component):
    type: Literal["load_balancer"]
    layer: Literal[4, 7] = 7
    data_processed_gb: float = Field(ge=0)


Component = Annotated[
    WebComponent
    | ApiComponent
    | ContainerComponent
    | ServerlessComponent
    | SqlDbComponent
    | NoSqlDbComponent
    | CacheComponent
    | QueueComponent
    | ObjectStorageComponent
    | CdnComponent
    | LoadBalancerComponent,
    Field(discriminator="type"),
]


class Connection(_Strict):
    source: str = Field(alias="from")
    target: str = Field(alias="to")


class ArchitectureSpec(_Strict):
    name: str = Field(min_length=1)
    description: str | None = None
    region: Region
    environment: Environment = "prod"
    monthly_egress_gb: float = Field(default=0, ge=0)
    components: list[Component] = Field(min_length=1)
    connections: list[Connection] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_ids(self):
        ids = [c.id for c in self.components]
        if len(ids) != len(set(ids)):
            raise ValueError("component ids must be unique")
        for conn in self.connections:
            for ref in (conn.source, conn.target):
                if ref not in ids:
                    raise ValueError(f"connection references unknown component '{ref}'")
        return self
