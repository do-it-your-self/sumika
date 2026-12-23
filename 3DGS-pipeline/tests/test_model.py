import hashlib
from dataclasses import replace

import httpx2
import pytest

from pipeline_setup.components import model as model_module
from pipeline_setup.components.model import Model
from pipeline_setup.errors import SetupError

REVISION = "0123456789abcdef0123456789abcdef01234567"
CONTENTS = {"config.json": "config", "base/weights.pt": "weights"}


@pytest.fixture
def model():
    files = {file: hashlib.sha256(text.encode()).hexdigest() for file, text in CONTENTS.items()}
    return Model(
        name="model",
        purpose="",
        download_bytes=0,
        disk_bytes=0,
        repository="owner/model",
        revision=REVISION,
        files=files,
    )


@pytest.mark.parametrize("requires_login", [True, False])
def test_downloads_the_listed_files_at_the_fixed_revision(
    monkeypatch, work_dir, model, requires_login
):
    model = replace(model, requires_login=requires_login)
    requests = []

    def download(repository, file, *, revision, local_dir, token):
        requests.append((repository, file, revision, local_dir, token))
        path = local_dir / file
        path.parent.mkdir(exist_ok=True)
        path.write_text(CONTENTS[file])

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    model.install(work_dir)

    folder = work_dir / "model-0123456"
    assert requests == [
        ("owner/model", "config.json", REVISION, folder, requires_login),
        ("owner/model", "base/weights.pt", REVISION, folder, requires_login),
    ]
    assert model.is_installed(work_dir)


def test_uses_the_files_that_are_already_there_without_downloading(monkeypatch, work_dir, model):
    folder = work_dir / "model-0123456"
    (folder / "base").mkdir(parents=True)
    for file, text in CONTENTS.items():
        (folder / file).write_text(text)

    def download(*args, **options):
        pytest.fail("ダウンロードした")

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    model.install(work_dir)

    assert model.is_installed(work_dir)


def test_downloads_only_the_missing_files(monkeypatch, work_dir, model):
    folder = work_dir / "model-0123456"
    folder.mkdir()
    (folder / "config.json").write_text("config")
    requests = []

    def download(repository, file, *, local_dir, **options):
        requests.append(file)
        path = local_dir / file
        path.parent.mkdir()
        path.write_text(CONTENTS[file])

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    model.install(work_dir)

    assert requests == ["base/weights.pt"]
    assert model.is_installed(work_dir)


def test_keeps_a_wrong_file_that_is_already_there_and_downloads_nothing(
    monkeypatch, work_dir, model
):
    weights = work_dir / "model-0123456" / "base" / "weights.pt"
    weights.parent.mkdir(parents=True)
    weights.write_text("something else")

    def download(*args, **options):
        pytest.fail("ダウンロードした")

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    with pytest.raises(SetupError, match=r"weights\.pt の中身が、定義の SHA-256 と違います"):
        model.install(work_dir)

    assert weights.read_text() == "something else"
    assert not model.is_installed(work_dir)


def test_tells_all_the_wrong_files_at_once(monkeypatch, work_dir, model):
    folder = work_dir / "model-0123456"
    (folder / "base").mkdir(parents=True)
    for file in CONTENTS:
        (folder / file).write_text("something else")

    def download(*args, **options):
        pytest.fail("ダウンロードした")

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    with pytest.raises(SetupError, match=r"config\.json、base/weights\.pt の中身が"):
        model.install(work_dir)


def test_deletes_a_downloaded_file_with_a_wrong_content(monkeypatch, work_dir, model):
    def download(repository, file, *, local_dir, **options):
        (local_dir / file).write_text("something else")

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    with pytest.raises(SetupError, match="SHA-256"):
        model.install(work_dir)

    assert not (work_dir / "model-0123456" / "config.json").exists()
    assert not model.is_installed(work_dir)


@pytest.mark.parametrize(
    "error",
    [
        OSError("Access to model owner/model is restricted"),
        httpx2.RemoteProtocolError("Server disconnected without sending a response."),
        RuntimeError("Task error: File reconstruction error"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_explains_when_the_download_fails(monkeypatch, work_dir, model, error):
    def fail(*args, **options):
        raise error

    monkeypatch.setattr(model_module, "hf_hub_download", fail)

    with pytest.raises(SetupError, match=str(error)):
        model.install(work_dir)

    assert not model.is_installed(work_dir)


def test_reuses_only_the_files_that_are_complete(work_dir, model):
    folder = work_dir / "model-0123456"
    (folder / ".cache").mkdir(parents=True)
    (folder / ".cache" / "weights.incomplete").write_text("wei")
    (folder / "config.json").write_text("config")

    assert model.reusable_bytes(folder) == len("config")
