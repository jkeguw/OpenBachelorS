import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import runtime_assets
from .helper import get_asset_filename
from .opening_side_story_reopen import ReopenWindow


SNAPSHOT_FILE = "obs_side_story_snapshot.dat"


@dataclass(frozen=True)
class FrozenSideStory:
    version: str
    window: ReopenWindow
    publication: runtime_assets.Publication

    def available(self):
        return self.publication.manifest.is_file() and all(
            Path(path).is_file() for path in self.publication.files.values()
        )


@lru_cache(maxsize=24)
def _read_snapshot(roots, version):
    try:
        marker = _snapshot_path(roots, version, SNAPSHOT_FILE)
        manifest = _snapshot_path(roots, version, runtime_assets.MANIFEST_NAME)
        if marker is None or manifest is None:
            return None
        row = json.loads(marker.read_bytes())
        client_manifest = json.loads(manifest.read_bytes())
        details = row["window"]
        source = row["sourceVersion"]
        files = row["files"]
        _, declared = runtime_assets.release_manifest(roots.release)
        declared = {
            **declared,
            **{path: row["sha256"] for path, row in runtime_assets.packaged_assets(
                runtime_assets.SIDE_STORY_RESOURCES.absolute(),
            ).items()},
        }
        if (
            details["identity"][:16] != version.rsplit("-", 1)[-1]
            or source.rsplit("-", 1)[0] != version.rsplit("-", 1)[0]
            or declared[f"{version}/{manifest.name}"] != row["manifestSha256"]
            or runtime_assets.digest(manifest) != row["manifestSha256"]
            or client_manifest["versionId"] != version
        ):
            return None
        paths = {}
        for name in files:
            if name != Path(name).name or not name.endswith(".dat") or name == SNAPSHOT_FILE or name in paths:
                return None
            path = _snapshot_path(roots, version, name)
            if path is None:
                return None
            paths[name] = str(path)
        index = client_manifest["manifestName"]
        if (
            Path(index).suffix != ".idx" or get_asset_filename(index) not in paths
            or not any(entry["name"] == index for entry in client_manifest["abInfos"])
        ):
            return None
        window = ReopenWindow(details["battleEndTime"], details["rewardEndTime"], details["activityId"])
        return FrozenSideStory(version, window, runtime_assets.Publication(manifest, source, paths, roots))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _snapshot_path(roots, version, filename):
    return runtime_assets.packaged_path(version, filename) or runtime_assets.release_path(roots, version, filename)


def frozen_snapshot_for_version(version):
    for roots in runtime_assets.read_roots():
        if snapshot := _read_snapshot(roots, version):
            return snapshot


def frozen_snapshot_for_activity(activity_id):
    from .opening_side_story_reopen import ACTIVITY_ID, build_reopen_window

    if activity_id == ACTIVITY_ID:
        return None
    roots = runtime_assets.active_roots()
    _, declared = runtime_assets.release_manifest(roots.release)
    packaged = runtime_assets.packaged_assets(runtime_assets.SIDE_STORY_RESOURCES.absolute())
    for path in dict.fromkeys([*packaged, *declared]):
        version, _, filename = path.partition("/")
        if filename != SNAPSHOT_FILE:
            continue
        snapshot = _read_snapshot(roots, version)
        if snapshot is None or snapshot.window.activity_id != activity_id:
            continue
        try:
            if build_reopen_window(snapshot.window.battle_end, activity_id) == snapshot.window:
                return snapshot
        except ValueError:
            return None
