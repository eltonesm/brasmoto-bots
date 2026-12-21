from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values

from brasmoto_bots.shared.exceptions import ConfigError

DEFAULT_ENVIRONMENT = "dev"
PRODUCTION_ENVIRONMENT = "prod"
CONFIG_DIR_VARIABLE = "CONFIG_DIR"
ENV_FILE_VARIABLE = "ENV_FILE"
ENVIRONMENT_VARIABLE = "APP_ENV"

_TRUE = {"true", "1", "yes", "on"}
_FALSE = {"false", "0", "no", "off"}


@dataclass(frozen=True)
class LoadedConfiguration:
    environment: str
    tree: dict[str, Any]
    bot: dict[str, Any]


def project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def config_dir() -> Path:
    override = (os.getenv(CONFIG_DIR_VARIABLE) or "").strip()
    return Path(override).resolve() if override else project_root() / "config"


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError as exc:
        raise ConfigError(f"Não foi possível ler {path.name}: {exc.strerror or type(exc).__name__}") from None
    except yaml.YAMLError as exc:
        raise ConfigError(f"YAML inválido em {path.name}: {exc}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name} deve conter um mapeamento no nível principal")
    return data


def merge_deep(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_deep(merged[key], value)
        else:
            merged[key] = value
    return merged


def _to_bool(name: str, value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _TRUE:
            return True
        if text in _FALSE:
            return False
    raise ConfigError(f"{name} deve ser true ou false (recebido {value!r})")


def _to_int(name: str, value: Any) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            pass
    raise ConfigError(f"{name} deve ser um número inteiro (recebido {value!r})")


def _to_float(name: str, value: Any) -> float:
    number: float | None = None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            pass
    if number is None or not math.isfinite(number):
        raise ConfigError(f"{name} deve ser um número decimal (recebido {value!r})")
    return number


def _convert(name: str, text: str, current: Any) -> Any:
    if isinstance(current, bool):
        return _to_bool(name, text)
    if isinstance(current, int):
        return _to_int(name, text)
    if isinstance(current, float):
        return _to_float(name, text)
    return text


def apply_environment_variables(tree: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in tree.items():
        name = f"{prefix}_{key}".upper() if prefix else key.upper()
        if isinstance(value, dict):
            result[key] = apply_environment_variables(value, name)
        elif (text := os.getenv(name)) is not None:
            result[key] = _convert(name, text, value)
        else:
            result[key] = value
    return result


def get_value(tree: dict[str, Any], path: str) -> Any:
    node: Any = tree
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"Configuração '{path}' ausente nos arquivos YAML")
        node = node[part]
    return node


def get_section(tree: dict[str, Any], path: str) -> dict[str, Any]:
    section = get_value(tree, path)
    if not isinstance(section, dict):
        raise ConfigError(f"A configuração '{path}' deve ser um mapeamento")
    return section


def _requested_environment() -> str:
    return (os.getenv(ENVIRONMENT_VARIABLE) or DEFAULT_ENVIRONMENT).strip().lower()


def get_str(tree: dict[str, Any], path: str) -> str:
    value = get_value(tree, path)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"Configuração '{path}' deve ser um texto não vazio")
    return value


def get_optional_str(tree: dict[str, Any], path: str) -> str:
    value = get_value(tree, path)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ConfigError(f"Configuração '{path}' deve ser um texto")
    return value.strip()


def get_bool(tree: dict[str, Any], path: str) -> bool:
    return _to_bool(path, get_value(tree, path))


def get_int(tree: dict[str, Any], path: str) -> int:
    return _to_int(path, get_value(tree, path))


def get_float(tree: dict[str, Any], path: str) -> float:
    return _to_float(path, get_value(tree, path))


def get_str_list(tree: dict[str, Any], path: str) -> tuple[str, ...]:
    value = get_value(tree, path)
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError(f"A configuração '{path}' deve ser uma lista")
    if not all(isinstance(item, str) for item in value):
        raise ConfigError(f"Todos os itens de '{path}' devem ser textos")
    return tuple(item for item in value if item.strip())


def _load_env_file(environment: str) -> None:
    if environment != DEFAULT_ENVIRONMENT:
        return
    explicit = (os.getenv(ENV_FILE_VARIABLE) or "").strip()
    path = Path(explicit) if explicit else project_root() / ".env"
    for key, value in dotenv_values(path).items():
        if key != ENVIRONMENT_VARIABLE and value is not None and key not in os.environ:
            os.environ[key] = value


def _read_bot(directory: Path, bot: str) -> dict[str, Any]:
    path = directory / "bots" / f"{bot}.yml"
    if not path.is_file():
        raise ConfigError(f"Configuração do bot {bot!r} não encontrada em {path.parent}")
    return {"bots": {bot.replace("-", "_"): _read_yaml(path)}}


def load_configuration(bot: str | None = None) -> LoadedConfiguration:
    environment = _requested_environment()
    _load_env_file(environment)
    directory = config_dir()
    profile = directory / f"application-{environment}.yml"
    if not profile.is_file():
        available = sorted(p.stem.removeprefix("application-") for p in directory.glob("application-*.yml"))
        raise ConfigError(f"APP_ENV desconhecido {environment!r}. Disponíveis: {', '.join(available)}")
    common = directory / "application.yml"
    if not common.is_file():
        raise ConfigError(f"application.yml não encontrado em {directory}")
    tree = _read_yaml(common)
    if bot:
        tree = merge_deep(tree, _read_bot(directory, bot))
    tree = apply_environment_variables(merge_deep(tree, _read_yaml(profile)))
    section = get_section(tree, f"bots.{bot.replace('-', '_')}") if bot else {}
    return LoadedConfiguration(environment, tree, section)
