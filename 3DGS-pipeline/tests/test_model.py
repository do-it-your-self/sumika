import pytest

from pipeline_setup.components import model as model_module
from pipeline_setup.components.model import Model
from pipeline_setup.errors import SetupError

REVISION = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def model():
    return Model(
        name="model",
        purpose="",
        download_bytes=0,
        disk_bytes=0,
        repository="owner/model",
        revision=REVISION,
        files=["config.json", "base/weights.pt"],
    )


def test_downloads_the_listed_files_at_the_fixed_revision(monkeypatch, work_dir, model):
    requests = []

    def download(repository, file, *, revision, local_dir):
        requests.append((repository, file, revision, local_dir))

    monkeypatch.setattr(model_module, "hf_hub_download", download)

    model.install(work_dir)

    folder = work_dir / "model-0123456"
    assert requests == [
        ("owner/model", "config.json", REVISION, folder),
        ("owner/model", "base/weights.pt", REVISION, folder),
    ]
    assert model.is_installed(work_dir)


def test_explains_when_the_access_is_refused(monkeypatch, work_dir, model):
    def refuse(*args, **options):
        raise OSError("Access to model owner/model is restricted")

    monkeypatch.setattr(model_module, "hf_hub_download", refuse)

    with pytest.raises(SetupError, match="restricted"):
        model.install(work_dir)

    assert not model.is_installed(work_dir)
