from collections.abc import Callable
from io import BytesIO
from zipfile import ZipFile

from . import opening_home_cosmetic_assets as cosmetics
from .opening_home_cosmetic_bundles import home_bundle_definitions
from .resource_patch import BundleCompiler, FieldEdit, Patch, ResourcePatchError
from .resource_patch_index import ResourceIndex


GIFT_HUB_COMPILER = "gift-hub"


def _picture_key(key):
    if len(key) != 1 or not isinstance(key[0], str) or not key[0] or "/" in key[0]:
        raise ResourcePatchError("Gift hub fields require a picture key")
    return key[0]


def _read_fields(name, member, keys):
    *_, pictures = cosmetics._read_gift_hub(member)
    return {key: pictures.get(_picture_key(key)) for key in keys}


def _apply_fields(name, member, edits):
    *layout, pictures = cosmetics._read_gift_hub(member)
    original = pictures.copy()
    for edit in edits:
        key = _picture_key(edit.key)
        if not isinstance(edit.value, str) or not edit.value.lower().startswith("arts/"):
            raise ResourcePatchError(f"Invalid gift cover address for {key}")
        pictures[key] = edit.value
    if pictures == original:
        return member
    with ZipFile(BytesIO(cosmetics._pack_gift_hub(name, *layout, pictures))) as archive:
        return archive.read(name)


def cosmetic_compilers() -> dict[str, BundleCompiler]:
    return {GIFT_HUB_COMPILER: BundleCompiler("1", _read_fields, _apply_fields)}


def cosmetic_hub_name(index: ResourceIndex) -> str:
    if cosmetics.GP_HUB not in index.addresses:
        raise ResourcePatchError("The base resource index has no gift cover hub")
    return index.addresses[cosmetics.GP_HUB].bundle


def cosmetic_patch(
    index: ResourceIndex, read_member: Callable[[str], bytes],
) -> tuple[Patch | None, dict[str, str], dict[str, str]]:
    """Return cover edits and the offer view for the same prospective publication."""
    name = cosmetic_hub_name(index)
    *_, pictures = cosmetics._read_gift_hub(read_member(name))
    original = pictures.copy()
    definitions = home_bundle_definitions()
    indexed = {
        address: index.addresses[address].bundle
        for address in cosmetics._indexed_art_paths(definitions, pictures)
        if address in index.addresses
    }
    covers, reasons = cosmetics._project_pictures(definitions, indexed, pictures)
    edits = tuple(
        FieldEdit(name, GIFT_HUB_COMPILER, (key,), original.get(key), value)
        for key, value in pictures.items() if original.get(key) != value
    )
    return Patch("home-cosmetic-bundles", edits) if edits else None, covers, reasons
