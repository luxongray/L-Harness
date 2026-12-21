"""
类路径解析：把 "module.path:Name" 字符串动态导入成类或对象
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

# 常见 LangChain 集成包：模块名（下划线）→ 安装包名（连字符）
_MODULE_TO_PACKAGE_HINTS: dict[str, str] = {
    "langchain_openai": "langchain-openai",
    "langchain_anthropic": "langchain-anthropic",
    "langchain_deepseek": "langchain-deepseek",
    "langchain_google_genai": "langchain-google-genai",
}


def _missing_dependency_hint(module_root: str) -> str:
    """为缺失的 provider 依赖生成安装提示"""
    package_name = _MODULE_TO_PACKAGE_HINTS.get(module_root, module_root.replace("_", "-"))
    return f"Install it with `uv add {package_name}` (or `pip install {package_name}`)."


def resolve_variable(variable_path: str, expected_type: type | tuple[type, ...] | None = None) -> Any:
    """把 "pkg.mod:name" 路径解析成模块中的对象"""
    # 步骤 1：拆成模块路径与属性名，并校验路径格式
    try:
        module_path, variable_name = variable_path.rsplit(":", 1)
    except ValueError as err:
        raise ImportError(f"{variable_path!r} does not look like a variable path. Example: langchain_openai:ChatOpenAI") from err
    if (
        not module_path
        or not variable_name
        or module_path.startswith(".")
        or module_path.endswith(".")
        or any(character.isspace() for character in variable_path)
    ):
        raise ImportError(f"{variable_path!r} does not look like a variable path. Example: langchain_openai:ChatOpenAI")

    # 步骤 2：导入模块，缺依赖时给出安装提示
    module_root = module_path.split(".", 1)[0]
    try:
        module = import_module(module_path)
    except ImportError as err:
        if isinstance(err, ModuleNotFoundError) or getattr(err, "name", None) == module_root:
            raise ImportError(f"Could not import module {module_path!r}. {_missing_dependency_hint(module_root)}") from err
        raise ImportError(f"Error importing module {module_path!r}: {err}") from err

    # 步骤 3：读取模块属性
    try:
        variable = getattr(module, variable_name)
    except AttributeError as err:
        raise ImportError(f"Module {module_path!r} does not define {variable_name!r}") from err

    # 步骤 4：可选的类型校验
    if expected_type is not None and not isinstance(variable, expected_type):
        expected_name = expected_type.__name__ if isinstance(expected_type, type) else " or ".join(item.__name__ for item in expected_type)
        raise ValueError(f"{variable_path} is not an instance of {expected_name}, got {type(variable).__name__}")

    return variable


def resolve_class(class_path: str, base_class: type | None = None) -> type:
    """把类路径解析成类对象，并可选校验它是指定基类的子类"""
    # 步骤 1：解析为对象并确认它是一个类
    resolved = resolve_variable(class_path)
    if not isinstance(resolved, type):
        raise TypeError(f"{class_path} is not a valid class")

    # 步骤 2：校验基类约束，配置写错在装配期就报错
    if base_class is not None and not issubclass(resolved, base_class):
        raise ValueError(f"{class_path} is not a subclass of {base_class.__name__}")

    return resolved
