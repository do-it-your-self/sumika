from dataclasses import dataclass
from pathlib import Path

import httpx2
from huggingface_hub import hf_hub_download

from pipeline_setup.components.folder_component import FolderComponent
from pipeline_setup.download import ensure_sha256, has_sha256
from pipeline_setup.errors import SetupError


@dataclass(frozen=True, kw_only=True)
class Model(FolderComponent):
    """Hugging Face に置かれているモデルの重み。

    ログインの要るモデルは、使う人が hf auth login で保存したログインを huggingface_hub が使う。
    先にフォルダーへ置いてある重みは、中身を確かめて、ダウンロードせずに使う。
    中身が違うときも、使う人が置いたものかもしれないので、消したり置き換えたりしない。
    """

    repository: str
    revision: str
    files: dict[str, str]
    requires_login: bool = False

    def folder(self, install_dir: Path) -> Path:
        return install_dir / f"{self.name}-{self.revision[:7]}"

    def definition_id(self) -> str:
        files = [f"{sha256} {file}" for file, sha256 in self.files.items()]
        return "\n".join([self.revision, *files])

    def reusable_bytes(self, folder: Path) -> int:
        # 途中までのファイルは huggingface_hub が取り直すので、数えない
        paths = [folder / file for file in self.files]
        return sum(path.stat().st_size for path in paths if path.is_file())

    def fill(self, folder: Path) -> None:
        # 大きなファイルをダウンロードしたあとで止まらないように、置いてあるものを先に確かめる
        self._ensure_existing_files_match(folder)
        for file, sha256 in self.files.items():
            path = folder / file
            if not path.is_file():
                self._download(file, folder)
                ensure_sha256(path, sha256)

    def _ensure_existing_files_match(self, folder: Path) -> None:
        wrong = []
        for file, sha256 in self.files.items():
            path = folder / file
            if path.is_file() and not has_sha256(path, sha256):
                wrong.append(file)
        if wrong:
            raise SetupError(
                f"{folder} にある {'、'.join(wrong)} の中身が、定義の SHA-256 と違います。"
                "正しいファイルに替えるか、ほかのフォルダーへ移してください"
                "（移すと、ダウンロードします）"
            )

    def _download(self, file: str, folder: Path) -> None:
        try:
            hf_hub_download(
                self.repository,
                file,
                revision=self.revision,
                local_dir=folder,
                # 期限の切れたログインが保存されていると、公開のモデルまで断られる
                token=self.requires_login,
            )
        # 通信が切れたときの例外は、取り方によって違う（httpx2 のものか、RuntimeError）
        except (OSError, httpx2.HTTPError, RuntimeError) as error:
            raise SetupError(f"{self.repository} の {file} を取れませんでした: {error}") from error
