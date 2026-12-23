"""
Agent 配置与读取：从数据目录读取 SOUL.md（Agent 个性、价值观、行为偏好）
"""

from __future__ import annotations

from pathlib import Path

from l_harness.config.app_config import resolve_config_path

# SOUL 文件名
SOUL_FILENAME = "SOUL.md"


def _resolve_data_dir() -> Path:
    """数据目录：config.yaml 所在项目根目录下的 data 目录"""
    return resolve_config_path().parent / "data"


def load_agent_soul() -> str | None:
    """从数据目录读取 SOUL.md 的内容

    Returns:
        SOUL.md 去掉首尾空白后的文本；文件不存在或内容为空时返回 None。
    """
    soul_path = _resolve_data_dir() / SOUL_FILENAME
    if not soul_path.exists():
        return None
    # utf-8-sig 兼容 Windows 编辑器写入的 BOM，避免 BOM 混进系统提示词
    content = soul_path.read_text(encoding="utf-8-sig").strip()
    return content or None
