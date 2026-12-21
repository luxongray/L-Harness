"""
工具配置：单个工具的配置模型 ToolConfig
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ToolConfig(BaseModel):
    """单个工具的配置"""

    # 允许任意工具扩展字段（api_key / max_results / include_domains 等），由具体工具自行读取
    model_config = ConfigDict(extra="allow")

    name: str = Field(description="工具配置名，例如 web_search")
    group: str = Field(description="工具分组名，用于按组筛选工具")
    use: str = Field(description="工具对象的导入路径，例如 l_harness.community.tinyfish.tools:web_search_tool")
