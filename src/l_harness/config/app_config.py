"""
应用配置读取：解析 config.yaml、展开环境变量引用并提供进程级配置缓存
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, PrivateAttr, model_validator

from l_harness.config.model_config import ModelConfig
from l_harness.config.tool_config import ToolConfig


class AppConfig(BaseModel):
    """应用配置，包含模型列表与工具列表"""

    models: list[ModelConfig] = Field(default_factory=list, description="可用模型配置列表")
    tools: list[ToolConfig] = Field(default_factory=list, description="可用工具配置列表")

    # name -> ModelConfig 的查询索引，由 _build_name_index 构建，不参与序列化
    _model_by_name: dict[str, ModelConfig] = PrivateAttr(default_factory=dict)
    # name -> ToolConfig 的查询索引，由 _build_name_index 构建，不参与序列化
    _tool_by_name: dict[str, ToolConfig] = PrivateAttr(default_factory=dict)

    @model_validator(mode="after")
    def _build_name_index(self) -> AppConfig:
        """按 name 建立 O(1) 查询索引，同名配置保留第一个"""
        model_index: dict[str, ModelConfig] = {}
        for model in self.models:
            model_index.setdefault(model.name, model)
        self._model_by_name = model_index

        tool_index: dict[str, ToolConfig] = {}
        for tool in self.tools:
            tool_index.setdefault(tool.name, tool)
        self._tool_by_name = tool_index
        return self

    def get_model_config(self, name: str) -> ModelConfig | None:
        """按配置名获取模型配置，不存在时返回 None"""
        return self._model_by_name.get(name)

    def get_tool_config(self, name: str) -> ToolConfig | None:
        """按配置名获取工具配置，不存在时返回 None"""
        return self._tool_by_name.get(name)

    @classmethod
    def from_file(cls, config_path: str | Path | None = None) -> AppConfig:
        """从 config.yaml 文件加载配置"""
        resolved_path = resolve_config_path(config_path)
        return cls.from_yaml_text(resolved_path.read_text(encoding="utf-8"))

    @classmethod
    def from_yaml_text(cls, text: str) -> AppConfig:
        """从 YAML 文本加载配置：解析 YAML → 展开环境变量 → Pydantic 校验"""
        data = yaml.safe_load(text) or {}
        # 整段被注释掉时 PyYAML 会解析成 None，当作未配置处理
        data = {key: value for key, value in data.items() if value is not None}
        data = _resolve_env_variables(data)
        return cls.model_validate(data)


def _resolve_env_variables(value: Any) -> Any:
    """递归展开配置中以 $ 开头的环境变量引用，未设置的环境变量直接报错"""
    # 步骤 1：字符串以 $ 开头时按环境变量名取值
    if isinstance(value, str) and value.startswith("$"):
        env_name = value[1:]
        env_value = os.getenv(env_name)
        if env_value is None:
            raise ValueError(f"Environment variable {env_name!r} is not set (referenced by config value {value!r})")
        return env_value
    # 步骤 2：字典与列表逐项递归处理
    if isinstance(value, dict):
        return {key: _resolve_env_variables(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve_env_variables(item) for item in value]
    return value


def resolve_config_path(config_path: str | Path | None = None) -> Path:
    """解析 config.yaml 的位置

    优先级：显式参数 > 环境变量 L_HARNESS_CONFIG_PATH > 从当前工作目录逐级向上查找
    > 源码仓库根目录
    """
    # 步骤 1：显式传入的路径，必须存在
    if config_path is not None:
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        return path

    # 步骤 2：环境变量指定的路径，同样要求存在
    env_path = os.getenv("L_HARNESS_CONFIG_PATH")
    if env_path:
        path = Path(env_path)
        if not path.exists():
            raise FileNotFoundError(f"Config file specified by L_HARNESS_CONFIG_PATH not found: {path}")
        return path

    # 步骤 3：从当前工作目录逐级向上查找
    cwd = Path.cwd()
    for directory in (cwd, *cwd.parents):
        candidate = directory / "config.yaml"
        if candidate.exists():
            return candidate

    # 步骤 4：回落到源码仓库根目录（src/l_harness/config/app_config.py 向上三层）
    project_config = Path(__file__).resolve().parents[3] / "config.yaml"
    if project_config.exists():
        return project_config

    raise FileNotFoundError("config.yaml not found; set L_HARNESS_CONFIG_PATH or create it in the project root")


# 进程级配置缓存，避免每次构建模型都重复读文件、解析 YAML
_app_config: AppConfig | None = None


def get_app_config(config_path: str | Path | None = None) -> AppConfig:
    """获取进程级缓存的 AppConfig，首次调用时从 config.yaml 加载"""
    global _app_config

    # 显式传入路径时强制重新加载
    if config_path is not None:
        _app_config = AppConfig.from_file(config_path)
        return _app_config

    # 默认懒加载一次后复用缓存
    if _app_config is None:
        _app_config = AppConfig.from_file()
    return _app_config


def reset_app_config() -> None:
    """清空进程级配置缓存，下次 get_app_config() 会重新读取文件"""
    global _app_config
    _app_config = None
