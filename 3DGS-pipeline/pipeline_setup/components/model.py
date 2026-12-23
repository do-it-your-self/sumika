from dataclasses import dataclass
from pathlib import Path

from huggingface_hub import hf_hub_download

from pipeline_setup.components.folder_component import FolderComponent
from pipeline_setup.errors import SetupError


@dataclass(frozen=True, kw_only=True)
class Model(FolderComponent):
    """Hugging Face に置かれているモデルの重み。

    申請の要るモデルは、使う人が hf auth login で保存したログインを huggingface_hub が使う。
    """

    repository: str
    revision: str
    files: list[str]

    def folder(self, install_dir: Path) -> Path:
        return install_dir / f"{self.name}-{self.revision[:7]}"

    def definition_id(self) -> str:
        return "\n".join([self.revision, *self.files])

    def fill(self, folder: Path) -> None:
        for file in self.files:
            try:
                hf_hub_download(self.repository, file, revision=self.revision, local_dir=folder)
            except OSError as error:
                raise SetupError(
                    f"{self.repository} の {file} を取れませんでした: {error}"
                ) from error
