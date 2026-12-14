"""Docker Compose rejects duplicate keys, but PyYAML silently keeps the last one."""

from pathlib import Path

import pytest
import yaml


class StrictLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader: StrictLoader, node: yaml.MappingNode) -> dict:
    keys = [loader.construct_object(key) for key, _ in node.value]
    repeated = sorted({str(k) for k in keys if keys.count(k) > 1})
    if repeated:
        raise ValueError(f"line {node.start_mark.line + 1}: duplicate keys {repeated}")
    return loader.construct_mapping(node)


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


@pytest.mark.parametrize("path", ["docker-compose.yml", ".github/workflows/ci.yml"])
def test_no_duplicate_keys(path: str) -> None:
    yaml.load(Path(path).read_text(), Loader=StrictLoader)
