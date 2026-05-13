"""Redis连接配置"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class RedisConfig(BaseSettings):
    """Redis连接配置，支持环境变量和.env文件"""

    host: str = Field(default="localhost", description="Redis主机地址")
    port: int = Field(default=6379, description="Redis端口")
    password: Optional[str] = Field(default=None, description="Redis密码")
    db: int = Field(default=0, description="默认数据库编号")
    username: Optional[str] = Field(default=None, description="Redis用户名（ACL）")
    ssl: bool = Field(default=False, description="是否使用SSL连接")

    # 安全配置
    read_only: bool = Field(default=True, description="只读模式（默认开启，禁止写/删除操作）")
    max_key_count: int = Field(default=100, description="SCAN返回最大键数量")
    max_value_length: int = Field(default=4096, description="值显示最大长度（字节）")
    key_prefix: Optional[str] = Field(default=None, description="只允许访问指定前缀的键")
    blocked_key_patterns: Optional[list[str]] = Field(
        default=None,
        description="禁止访问的键模式列表（支持通配符，如 token_*）"
    )

    # 连接配置
    socket_timeout: int = Field(default=5, description="连接超时（秒）")
    socket_connect_timeout: int = Field(default=5, description="连接建立超时（秒）")
    max_connections: int = Field(default=10, description="连接池最大连接数")

    model_config = {
        "env_prefix": "REDIS_MCP_",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }
