"""Publish an immutable pair. Interrupted copies never occupy the final name."""
from pathlib import Path
import shutil
import secrets

from executor import digest, require
from intruoyi_release_contract import TAG_PATTERN
from nas_connection import connect_nas


def copy_verified(folder, manifest, parent):
    tag = manifest['releaseTag']
    require(TAG_PATTERN.fullmatch(tag), '增量版本号不正确')
    destination = parent/tag
    names = ('release.tar','manifest.json')
    checksums = {name:digest(folder/name) for name in names}

    def verify(path):
        require(path.is_dir() and not path.is_symlink() and {p.name for p in path.iterdir()} == set(names)
                and all(not (path/name).is_symlink() and digest(path/name) == checksums[name] for name in names),
                'NAS 增量包不完整或同名目录内容不同，已保留现场')

    parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        # TemporaryDirectory requests a private 0700 ACL on Windows SMB.
        # Create a unique sibling with the share's normal inherited permissions.
        candidate = parent/('upload-'+tag+'-'+secrets.token_hex(12))
        candidate.mkdir()
        for name in names:
            shutil.copyfile(folder/name,candidate/name)
        verify(candidate)
        # A failed attempt remains isolated. Never delete a shared path on error.
        candidate.rename(destination)
    verify(destination)
    return str(destination)


def publish_nas(folder, manifest, nas_path, credentials_file):
    connect_nas(nas_path, credentials_file)
    return copy_verified(folder, manifest, Path(nas_path))
