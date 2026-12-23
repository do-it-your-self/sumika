import re

from pipeline_setup.catalog import load_components
from pipeline_setup.locations import PIPELINE_DIR
from pipeline_setup.sizes import gigabytes


def test_the_table_tells_the_sizes_in_the_definition():
    readme = (PIPELINE_DIR / "README.md").read_text(encoding="utf-8")
    # 名前の後ろの（バージョン）は読まない
    table = re.findall(r"^\| ([\w-]+)\S* \|.* \| (\S+ GB) \| (\S+ GB) \|", readme, re.MULTILINE)

    components = load_components()
    expected = [
        (component.name, gigabytes(component.download_bytes), gigabytes(component.disk_bytes))
        for component in components
    ]
    total_download = sum(component.download_bytes for component in components)
    total_disk = sum(component.disk_bytes for component in components)
    expected.append(("合計", gigabytes(total_download), gigabytes(total_disk)))

    assert table == expected
