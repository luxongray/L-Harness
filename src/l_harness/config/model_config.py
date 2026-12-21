"""
模型配置：单个模型的配置模型 ModelConfig
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ModelConfig(BaseModel):
    """单个模型的配置"""

    # 允许任意 provider 扩展字段（api_key / base_url / temperature 等），构造模型时透传
    model_config = ConfigDict(extra="allow")

    name: str = Field(description="模型配置名")
    use: str = Field(description="LangChain 模型类的导入路径，例如 langchain_openai:ChatOpenAI")
    model: str = Field(description="provider 侧的真实模型 ID")
    display_name: str | None = Field(default=None, description="界面展示名称")
    description: str | None = Field(default=None, description="模型说明")
