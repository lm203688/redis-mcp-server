"""MCP Server for Redis - 主服务入口"""

import json
import logging
from typing import Optional

from fastmcp import FastMCP

from .config import RedisConfig
from .db import RedisConnection

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

config = RedisConfig()
db = RedisConnection(config)

mcp = FastMCP(
    "Redis MCP Server",
    instructions=(
        "这是一个Redis的MCP服务器。"
        "你可以通过它来查看Redis中的键、读取值、分析内存使用。"
        "\n\n安全说明："
        "\n- 默认为只读模式，只能查看键和值"
        "\n- 写操作（SET/DELETE/EXPIRE）需要显式关闭只读模式"
        "\n- 可以通过环境变量配置键前缀过滤和禁止访问的键模式"
    ),
)


# ============================================================
# 工具（Tools）
# ============================================================


@mcp.tool()
def ping() -> str:
    """测试Redis连接是否正常"""
    try:
        result = db.ping()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def server_info(section: Optional[str] = None) -> str:
    """获取Redis服务器信息

    Args:
        section: 信息分区（server/clients/memory/persistence/stats/replication/cpu/keyspace），不填则返回全部
    """
    try:
        result = db.info(section)
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def db_size() -> str:
    """获取当前数据库的键数量"""
    try:
        result = db.dbsize()
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def scan_keys(pattern: str = "*", count: Optional[int] = None) -> str:
    """扫描匹配的键

    Args:
        pattern: 匹配模式（如 user:* 、session:* ），默认 *
        count: 最多返回键数量，默认100
    """
    try:
        result = db.scan_keys(pattern, count)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def get_key_type(key: str) -> str:
    """获取键的类型和TTL

    Args:
        key: Redis键名
    """
    try:
        result = db.get_key_type(key)
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def get_key_value(key: str) -> str:
    """自动识别键类型并获取值（支持string/list/set/hash/zset）

    Args:
        key: Redis键名
    """
    try:
        result = db.get_key_value(key)
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def get_hash(key: str) -> str:
    """获取哈希类型的所有字段和值

    Args:
        key: Redis键名
    """
    try:
        result = db.get_hash(key)
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def get_memory_usage(key: str) -> str:
    """获取键的内存使用量

    Args:
        key: Redis键名
    """
    try:
        result = db.get_memory_usage(key)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def set_string(key: str, value: str, ex: Optional[int] = None) -> str:
    """设置字符串值（需要关闭只读模式）

    Args:
        key: Redis键名
        value: 要设置的值
        ex: 过期时间（秒），不填则永不过期
    """
    try:
        result = db.set_string(key, value, ex)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def delete_keys(keys: list[str]) -> str:
    """删除键（需要关闭只读模式）

    Args:
        keys: 要删除的键名列表
    """
    try:
        result = db.delete_keys(keys)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@mcp.tool()
def set_expire(key: str, seconds: int) -> str:
    """设置键的过期时间（需要关闭只读模式）

    Args:
        key: Redis键名
        seconds: 过期时间（秒）
    """
    try:
        result = db.set_expire(key, seconds)
        return json.dumps(result, ensure_ascii=False, indent=2)
    except PermissionError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


# ============================================================
# 提示词（Prompts）
# ============================================================


@mcp.prompt()
def analyze_redis() -> str:
    """生成Redis分析提示词"""
    return """请分析Redis实例的状态：

1. 使用 server_info 获取服务器信息
2. 使用 db_size 查看键数量
3. 使用 scan_keys 查看键的分布模式
4. 对重要键使用 get_key_type 和 get_key_value 查看内容
5. 使用 get_memory_usage 分析内存占用
6. 总结Redis的使用情况、内存分布、键模式
7. 提出优化建议（如有）

请用中文回答。"""


@mcp.prompt()
def find_keys_by_pattern(pattern: str) -> str:
    """生成键搜索提示词"""
    return f"""请搜索Redis中匹配 '{pattern}' 的键：

1. 使用 scan_keys 搜索匹配的键
2. 对每个键使用 get_key_type 查看类型
3. 对重要键使用 get_key_value 查看值
4. 使用 get_memory_usage 查看内存占用
5. 总结搜索结果

请用中文回答。"""


# ============================================================
# 启动入口
# ============================================================


def main():
    """启动MCP Server"""
    logger.info(
        f"Redis MCP Server 启动 | "
        f"主机: {config.host}:{config.port} | "
        f"数据库: {config.db} | "
        f"只读模式: {'是' if config.read_only else '否'}"
    )
    mcp.run()


if __name__ == "__main__":
    main()
