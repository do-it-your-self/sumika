"""成果物の JSON の形：一覧（manifest.json）、値のファイル、粒ごとのラベルの説明。

スキャンを作る側との約束にあたる。読み込んだスキャンは入れ直せないので、形の合わない
ファイルは読み込まずに断る。
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.facts.schemas import FactSource, FactStatus
from app.facts.validation import refuse_deep_value

Vec3 = tuple[float, float, float]
MatrixRow = tuple[float, float, float, float]


class ArtifactPath(BaseModel):
    """成果物の場所。保存先の名前と、その下のパスで表す。"""

    root: Literal["data"]
    # data/ の外に出る .. と、S3 では別のキーになる \ や // を断る
    path: Annotated[str, Field(pattern=r"^scans(/\w[\w.-]*)+$")]


class ManifestScan(BaseModel):
    """スキャンの名前と座標。項目の名前は、scans のカラムと同じ。"""

    key: str
    room_key: str | None
    name: str
    frame: str
    units: str
    colmap_to_viewer: tuple[MatrixRow, MatrixRow, MatrixRow, MatrixRow]


class ManifestFiles(BaseModel):
    web_splat: ArtifactPath  # 画面が読む Splat（.sog）
    splat_labels: ArtifactPath  # 粒ごとのラベルの 3 つのファイルの、名前の共通の部分
    colmap_model: ArtifactPath  # COLMAP が求めた撮影位置のフォルダー
    photos_dir: ArtifactPath  # 写真のフォルダー
    frames_csv: ArtifactPath  # 写真の時刻と、ぼやけの点数


class Manifest(BaseModel):
    """成果物の一覧。parts は、一覧と同じフォルダーにある値のファイルの名前。"""

    format: Literal["scene-bundle/1"]
    scan: ManifestScan
    files: ManifestFiles
    parts: list[str]


class PartOpening(BaseModel):
    """窓かドア。object は、窓やドアである物の ref。"""

    type: Literal["opening"]
    ref: str
    object: str
    kind: Literal["window", "door"]


class PartEntity(BaseModel):
    """窓とドアのほかの、値や関係を付けるもの。"""

    type: Literal["scan", "level", "space", "object", "photo"]
    ref: str


class PartRelation(BaseModel):
    """subject（主）と target（相手）の関係。どちらも ref で指す。"""

    ref: str
    kind: str
    subject: str
    target: str


class PartFact(BaseModel):
    """subject の ref が指すものについての値。status が無ければ、採用の規則で決める。

    読み落としたまま入れると、あとから入れ直せないので、知らない項目があれば断る。
    """

    model_config = ConfigDict(extra="forbid")

    subject: str
    key: str
    value: Any
    unit: str | None = None
    frame: str | None = None
    source: FactSource
    method: dict[str, Any]
    uncertainty: dict[str, Any] | None = None
    evidence: list[Any] | None = None
    status: FactStatus | None = None

    _refuse_deep_value = field_validator("*")(refuse_deep_value)


class PartObjectPhoto(BaseModel):
    """物が写っている写真 1 枚。photo は写真のファイル名。"""

    photo: str
    rank: int
    visible_splats: int
    agreeing_splats: int
    box_px: tuple[int, int, int, int]
    in_frame: bool


class PartObjectPhotos(BaseModel):
    """object は、粒ごとの物のファイルにある番号。"""

    object: int
    photos: list[PartObjectPhoto]


class ScenePart(BaseModel):
    """値のファイル。1 つの工程が測った値や関係をまとめてある。"""

    format: Literal["scene-part/1"]
    entities: list[Annotated[PartOpening | PartEntity, Field(discriminator="type")]] = []
    relations: list[PartRelation] = []
    facts: list[PartFact] = []
    object_photos: list[PartObjectPhotos] = []


class LabeledSplat(BaseModel):
    sha256: str


class SplatLabel(BaseModel):
    id: int
    name: str
    ja: str
    kind: str


class SplatBox(BaseModel):
    min: Vec3
    max: Vec3


class SplatObject(BaseModel):
    id: int
    label: int
    splats: int
    box: SplatBox


class SplatLabels(BaseModel):
    """粒ごとのラベルの説明（splat-labels.json）。splat は、ラベルを付けた Splat のファイル。"""

    splat: LabeledSplat
    splats: int
    labels: list[SplatLabel]
    objects: list[SplatObject]
    method: dict[str, Any]
