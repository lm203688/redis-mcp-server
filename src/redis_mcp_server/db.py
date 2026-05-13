"""Redis连接管理"""

import redis as redis_lib
from redis.connection import ConnectionPool
from typing import Any, Optional
import fnmatch
import json
import logging

from .config import RedisConfig

logger = logging.getLogger(__name__)


class RedisConnection:
    """Redis连接管理器，支持连接池和安全控制"""

    def __init__(self, config: RedisConfig):
        self.config = config
        self._pool = ConnectionPool(
            host=config.host,
            port=config.port,
            password=config.password,
            username=config.username,
            db=config.db,
            ssl=config.ssl,
            socket_timeout=config.socket_timeout,
            socket_connect_timeout=config.socket_connect_timeout,
            max_connections=config.max_connections,
            decode_responses=True,
        )
        self._client = redis_lib.Redis(connection_pool=self._pool)

    @property
    def client(self) -> redis_lib.Redis:
        """获取Redis客户端"""
        return self._client

    def _is_key_blocked(self, key: str) -> bool:
        """检查键是否在禁止访问列表中"""
        if self.config.blocked_key_patterns:
            for pattern in self.config.blocked_key_patterns:
                if fnmatch.fnmatch(key, pattern):
                    return True
        return False

    def _is_key_allowed(self, key: str) -> bool:
        """检查键是否允许访问（前缀过滤+黑名单）"""
        if self._is_key_blocked(key):
            return False
        if self.config.key_prefix and not key.startswith(self.config.key_prefix):
            return False
        return True

    def _check_write_permission(self) -> None:
        """检查是否有写权限"""
        if self.config.read_only:
            raise PermissionError(
                "当前为只读模式，写操作被禁止。"
                "如需开启写操作，请设置 REDIS_MCP_READ_ONLY=false"
            )

    def _truncate_value(self, value: str) -> str:
        """截断过长的值"""
        if len(value) > self.config.max_value_length:
            return value[: self.config.max_value_length] + "\n... (已截断)"
        return value

    # ============================================================
    # 只读操作
    # ============================================================

    def ping(self) -> dict[str, Any]:
        """测试Redis连接"""
        result = self._client.ping()
        return {"connected": result, "host": self.config.host, "port": self.config.port}

    def info(self, section: Optional[str] = None) -> dict[str, Any]:
        """获取Redis服务器信息"""
        raw = self._client.info(section)
        # 转换非序列化类型
        result = {}
        for k, v in raw.items():
            if isinstance(v, (int, float, str, bool)):
                result[k] = v
            elif isinstance(v, bytes):
                result[k] = v.decode("utf-8", errors="replace")
            elif isinstance(v, dict):
                result[k] = {sk: sv for sk, sv in v.items() if isinstance(sv, (int, float, str, bool))}
            else:
                result[k] = str(v)
        return result

    def dbsize(self) -> dict[str, Any]:
        """获取当前数据库键数量"""
        return {"db": self.config.db, "key_count": self._client.dbsize()}

    def scan_keys(
        self, pattern: str = "*", count: Optional[int] = None
    ) -> dict[str, Any]:
        """扫描匹配的键"""
        max_count = count or self.config.max_key_count
        keys = []
        cursor = 0
        while True:
            cursor, batch = self._client.scan(cursor=cursor, match=pattern, count=min(max_count, 100))
            keys.extend(batch)
            if cursor == 0 or len(keys) >= max_count:
                break
        keys = keys[:max_count]
        # 过滤不允许访问的键
        keys = [k for k in keys if self._is_key_allowed(k)]
        return {
            "pattern": pattern,
            "keys": keys,
            "count": len(keys),
            "truncated": len(keys) >= max_count,
        }

    def get_key_type(self, key: str) -> dict[str, Any]:
        """获取键的类型"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        key_type = self._client.type(key)
        ttl = self._client.ttl(key)
        return {
            "key": key,
            "type": key_type,
            "ttl": ttl if ttl >= 0 else ("永不过期" if ttl == -1 else "键不存在"),
        }

    def get_string(self, key: str) -> dict[str, Any]:
        """获取字符串类型的值"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        value = self._client.get(key)
        if value is None:
            return {"key": key, "type": "string", "value": None, "exists": False}
        return {
            "key": key,
            "type": "string",
            "value": self._truncate_value(value),
            "length": len(value),
            "truncated": len(value) > self.config.max_value_length,
            "exists": True,
        }

    def get_list(self, key: str, start: int = 0, end: int = -1) -> dict[str, Any]:
        """获取列表类型的值"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        length = self._client.llen(key)
        if length == 0:
            return {"key": key, "type": "list", "values": [], "length": 0, "exists": False}
        values = self._client.lrange(key, start, end)
        truncated_values = [self._truncate_value(v) for v in values]
        return {
            "key": key,
            "type": "list",
            "values": truncated_values,
            "length": length,
            "returned": len(values),
            "truncated": len(values) > self.config.max_key_count,
            "exists": True,
        }

    def get_set(self, key: str) -> dict[str, Any]:
        """获取集合类型的值"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        size = self._client.scard(key)
        if size == 0:
            return {"key": key, "type": "set", "values": [], "size": 0, "exists": False}
        members = list(self._client.sscan_iter(key, count=self.config.max_key_count))
        members = members[: self.config.max_key_count]
        return {
            "key": key,
            "type": "set",
            "values": [self._truncate_value(m) for m in members],
            "size": size,
            "returned": len(members),
            "truncated": len(members) >= self.config.max_key_count,
            "exists": True,
        }

    def get_hash(self, key: str) -> dict[str, Any]:
        """获取哈希类型的值"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        size = self._client.hlen(key)
        if size == 0:
            return {"key": key, "type": "hash", "fields": {}, "size": 0, "exists": False}
        fields = {}
        for field, value in self._client.hscan_iter(key, count=self.config.max_key_count):
            if len(fields) >= self.config.max_key_count:
                break
            fields[field] = self._truncate_value(value)
        return {
            "key": key,
            "type": "hash",
            "fields": fields,
            "size": size,
            "returned": len(fields),
            "truncated": len(fields) >= self.config.max_key_count,
            "exists": True,
        }

    def get_zset(
        self, key: str, start: int = 0, end: int = -1, with_scores: bool = True
    ) -> dict[str, Any]:
        """获取有序集合类型的值"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        size = self._client.zcard(key)
        if size == 0:
            return {"key": key, "type": "zset", "members": [], "size": 0, "exists": False}
        raw = self._client.zrange(key, start, end, withscores=with_scores)
        members = []
        for item in raw:
            if with_scores:
                members.append({"member": self._truncate_value(item[0]), "score": item[1]})
            else:
                members.append({"member": self._truncate_value(item)})
        return {
            "key": key,
            "type": "zset",
            "members": members[: self.config.max_key_count],
            "size": size,
            "returned": len(members),
            "truncated": len(members) >= self.config.max_key_count,
            "exists": True,
        }

    def get_key_value(self, key: str) -> dict[str, Any]:
        """自动识别键类型并获取值"""
        key_info = self.get_key_type(key)
        key_type = key_info["type"]

        if key_type == "string":
            return self.get_string(key)
        elif key_type == "list":
            return self.get_list(key)
        elif key_type == "set":
            return self.get_set(key)
        elif key_type == "hash":
            return self.get_hash(key)
        elif key_type == "zset":
            return self.get_zset(key)
        else:
            return {"key": key, "type": key_type, "note": f"暂不支持 {key_type} 类型的自动读取"}

    def get_memory_usage(self, key: str) -> dict[str, Any]:
        """获取键的内存使用量"""
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        usage = self._client.memory_usage(key)
        return {
            "key": key,
            "memory_bytes": usage,
            "memory_human": f"{usage / 1024:.2f} KB" if usage and usage >= 1024 else f"{usage} B" if usage else "N/A",
        }

    # ============================================================
    # 写操作
    # ============================================================

    def set_string(self, key: str, value: str, ex: Optional[int] = None) -> dict[str, Any]:
        """设置字符串值"""
        self._check_write_permission()
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        self._client.set(key, value, ex=ex)
        return {"key": key, "action": "set", "success": True, "ttl": ex}

    def delete_keys(self, keys: list[str]) -> dict[str, Any]:
        """删除键"""
        self._check_write_permission()
        # 检查所有键是否允许访问
        for key in keys:
            if not self._is_key_allowed(key):
                raise PermissionError(f"键 '{key}' 不允许访问")
        deleted = self._client.delete(*keys)
        return {"keys": keys, "deleted_count": deleted, "success": True}

    def set_expire(self, key: str, seconds: int) -> dict[str, Any]:
        """设置键的过期时间"""
        self._check_write_permission()
        if not self._is_key_allowed(key):
            raise PermissionError(f"键 '{key}' 不允许访问")
        result = self._client.expire(key, seconds)
        return {"key": key, "expire_seconds": seconds, "success": result}

    def close(self):
        """关闭连接池"""
        self._pool.disconnect()
