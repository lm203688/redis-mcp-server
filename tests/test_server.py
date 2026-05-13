"""Redis MCP Server 测试套件"""

import pytest
import os

os.environ.setdefault("REDIS_MCP_HOST", "localhost")
os.environ.setdefault("REDIS_MCP_PORT", "6379")
os.environ.setdefault("REDIS_MCP_READ_ONLY", "true")

from redis_mcp_server.config import RedisConfig
from redis_mcp_server.db import RedisConnection


class TestRedisConfig:
    def test_default_config(self):
        config = RedisConfig()
        assert config.host == "localhost"
        assert config.port == 6379
        assert config.read_only is True
        assert config.max_key_count == 100
        assert config.max_value_length == 4096

    def test_custom_config(self):
        config = RedisConfig(
            host="10.0.0.1", port=6380, password="secret",
            db=1, read_only=False, key_prefix="app:",
        )
        assert config.host == "10.0.0.1"
        assert config.port == 6380
        assert config.password == "secret"
        assert config.db == 1
        assert config.read_only is False
        assert config.key_prefix == "app:"

    def test_extra_env_ignored(self):
        """DATABASE_URL等无关环境变量不应导致错误"""
        config = RedisConfig()
        assert config.host == "localhost"


class TestKeyAccess:
    def test_blocked_key_pattern(self):
        config = RedisConfig(blocked_key_patterns=["token_*", "secret_*"])
        db = RedisConnection(config)
        assert db._is_key_blocked("token_abc123")
        assert db._is_key_blocked("secret_config")
        assert not db._is_key_blocked("user:123")

    def test_key_prefix_filter(self):
        config = RedisConfig(key_prefix="app:")
        db = RedisConnection(config)
        assert db._is_key_allowed("app:user:1")
        assert not db._is_key_allowed("sys:config")

    def test_prefix_and_blocklist_combined(self):
        config = RedisConfig(key_prefix="app:", blocked_key_patterns=["app:secret_*"])
        db = RedisConnection(config)
        assert db._is_key_allowed("app:user:1")
        assert not db._is_key_allowed("app:secret_key")  # 在黑名单
        assert not db._is_key_allowed("sys:config")  # 不符合前缀

    def test_no_restrictions(self):
        config = RedisConfig()
        db = RedisConnection(config)
        assert db._is_key_allowed("anything")


class TestWritePermission:
    def test_write_blocked_in_readonly(self):
        config = RedisConfig(read_only=True)
        db = RedisConnection(config)
        with pytest.raises(PermissionError, match="只读模式"):
            db._check_write_permission()

    def test_write_allowed_when_not_readonly(self):
        config = RedisConfig(read_only=False)
        db = RedisConnection(config)
        db._check_write_permission()  # 不应抛异常


class TestValueTruncation:
    def test_short_value_not_truncated(self):
        config = RedisConfig(max_value_length=10)
        db = RedisConnection(config)
        assert db._truncate_value("hello") == "hello"

    def test_long_value_truncated(self):
        config = RedisConfig(max_value_length=10)
        db = RedisConnection(config)
        result = db._truncate_value("a" * 20)
        assert len(result) < 25  # 10 + 截断提示
        assert "截断" in result


class TestMCPTools:
    def setup_method(self):
        from redis_mcp_server import server
        self.server = server

    def test_server_has_tools(self):
        tool_names = list(self.server.mcp._tool_manager._tools.keys())
        expected = [
            "ping", "server_info", "db_size", "scan_keys",
            "get_key_type", "get_key_value", "get_hash",
            "get_memory_usage", "set_string", "delete_keys", "set_expire",
        ]
        for t in expected:
            assert t in tool_names, f"缺少工具: {t}"

    def test_server_has_prompts(self):
        prompt_names = list(self.server.mcp._prompt_manager._prompts.keys())
        expected = ["analyze_redis", "find_keys_by_pattern"]
        for p in expected:
            assert p in prompt_names, f"缺少提示词: {p}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
