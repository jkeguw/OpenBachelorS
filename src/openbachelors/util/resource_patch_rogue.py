from collections.abc import Callable
from dataclasses import dataclass
from hashlib import md5, sha256
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipDataError

from .helper import get_asset_filename
from .resource_inputs import AssetInput, Digest
from .resource_patch import BundleArchive, BundleMetadata, Patch, ReplaceBundle, ResourcePatchError, _load_manifest
from .resource_patch_index import AssetRoute, BundleRoute, ResourceIndexError, read_resource_index


@dataclass(frozen=True)
class RogueSceneRepair:
    stage: str
    version: str
    asset: AssetRoute
    bundle: BundleRoute
    cid: int
    pack: str
    update_hash: str
    member_digest: Digest
    transport_digest: Digest

    def __post_init__(self):
        if (
            self.asset.bundle != self.bundle.name or self.member_digest.algorithm != "md5"
            or self.transport_digest.algorithm != "sha256"
            or not self.member_digest.size or not self.transport_digest.size
        ):
            raise ValueError("A scene repair needs consistent routes and pinned member and transport identities")


_BLACKFLOW_ADDRESS = "scenes/obt/roguelike/ro6/level_rogue6_b-4/level_rogue6_b-4"
_BLACKFLOW_MEMBER = f"{_BLACKFLOW_ADDRESS}.ab"

BLACKFLOW_REPAIR = RogueSceneRepair(
    stage="ro6_b_4",
    version="26-11-27-15-06-12-14016618",
    asset=AssetRoute(_BLACKFLOW_ADDRESS, _BLACKFLOW_MEMBER, "level_rogue6_b-4", f"dyn/{_BLACKFLOW_ADDRESS}.unity"),
    bundle=BundleRoute(_BLACKFLOW_MEMBER, cacheable=True, scc=11559, direct=(
        "[uc]shaders.e9507f.ab",
        "arts/[pack]common.8dcacb.ab",
        "arts/maps/effect.749657.ab",
        "arts/maps/map_flowersea/bkg_mesh.3350dd.ab",
        "arts/maps/map_flowersea/res.a06d50.ab",
        "arts/maps/playmodeprofile.a1cca0.ab",
        "arts/maps/sceneeffectprofile.7ada76.ab",
        "arts/ui/[uc]battlecommon.2de1fa.ab",
        "arts/ui/[uc]fxcommon.512bd6.ab",
        "battle/[pack]common.79ac0a.ab",
        "anon/508dbc8e5479f0c8b4b24cf1d9c558e8.bin",
        "scenes/lightingsettings/lighting_settings.ab",
        f"{_BLACKFLOW_ADDRESS}/lightingdata.ab",
        "shaders/special.c3e442.ab",
        "shaders/standarddirectional.1ef159.ab",
        "anon/4d9852fb8b507754df8e18a4c5f2e07f.bin",
        "anon/c43f29ece5d302ba5b24e1f1aee81907.bin",
    )),
    cid=14759,
    pack="lpack_scene10",
    update_hash="14870cbb744efe4134f563e778915742",
    member_digest=Digest("md5", "f82a27afbed8b74aa6ddad0121ed396a", 3164731),
    transport_digest=Digest("sha256", "4082cd4bb8924231e8913569f5982dd22c83133b6571aeea0c44d21a625f0c8c", 2556147),
)


def rogue_repair_input(manifest_bytes, raw_index, *, enabled=False, repair=BLACKFLOW_REPAIR) -> AssetInput | None:
    """Declare the original standalone transport when the selected stock route matches the repair."""
    if not enabled:
        return None
    manifest, entries, _ = _load_manifest(manifest_bytes, raw_index)
    version = manifest["versionId"]
    if version != repair.version:
        raise ResourcePatchError(f"Roguelike scene {repair.stage} requires its pinned stock version {repair.version}")

    name = repair.bundle.name
    expected = {
        "hash": repair.update_hash, "md5": repair.member_digest.value, "cid": repair.cid,
        "pid": repair.pack, "abSize": repair.member_digest.size, "totalSize": repair.transport_digest.size,
    }
    entry = entries.get(name)
    if entry is None or any(entry.get(key) != value for key, value in expected.items()):
        raise ResourcePatchError(f"Roguelike scene manifest entry differs from its verified repair: {repair.stage}")
    try:
        index = read_resource_index(raw_index)
    except ResourceIndexError as error:
        raise ResourcePatchError(f"Cannot read the stock index for roguelike scene {repair.stage}") from error
    if (
        index.addresses.get(repair.asset.address) != repair.asset or index.bundles.get(name) != repair.bundle
        or any(dependency not in entries for dependency in repair.bundle.direct + repair.bundle.closure)
    ):
        raise ResourcePatchError(f"Roguelike scene index route or dependencies differ: {repair.stage}")
    return AssetInput("Android", version, get_asset_filename(name), transport=(repair.transport_digest,))


def rogue_repair_patch(
    manifest_bytes, raw_index, read_transport: Callable[[AssetInput], bytes], *, enabled=False, repair=BLACKFLOW_REPAIR,
) -> Patch | None:
    """Publish the pinned original scene separately from its missing aggregate pack."""
    asset = rogue_repair_input(manifest_bytes, raw_index, enabled=enabled, repair=repair)
    if asset is None:
        return None
    payload = read_transport(asset)
    if (
        not isinstance(payload, bytes) or len(payload) != repair.transport_digest.size
        or sha256(payload).hexdigest() != repair.transport_digest.value
    ):
        raise ResourcePatchError(f"Roguelike scene transport SHA-256 or size mismatch: {repair.stage}")

    name = repair.bundle.name
    try:
        with ZipFile(BytesIO(payload)) as package:
            if package.namelist() != [name]:
                raise ResourcePatchError(f"Unexpected archive membership for roguelike scene {repair.stage}")
            member = package.read(name)
    except (BadZipFile, OSError, RuntimeError, ZipDataError) as error:
        raise ResourcePatchError(f"Invalid archive for roguelike scene {repair.stage}") from error
    if len(member) != repair.member_digest.size or md5(member).hexdigest() != repair.member_digest.value:
        raise ResourcePatchError(f"Roguelike scene member checksum or size mismatch: {repair.stage}")

    archive = BundleArchive(payload, sha256(member).hexdigest())
    metadata = BundleMetadata(hash=repair.update_hash, md5=repair.member_digest.value)
    return Patch(
        f"rogue-repair:{repair.stage}", (ReplaceBundle(name, repair.member_digest.value, archive, metadata),),
        inputs=(repair.transport_digest.value,), parameters={"stage": repair.stage},
    )
