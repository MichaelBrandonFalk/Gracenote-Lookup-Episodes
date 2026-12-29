#!/usr/bin/env python3
"""Verify the public release ZIP before atomically writing the Sweet Suite feed."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import posixpath
import re
import stat
import subprocess
import tempfile
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import zipfile

REPO = 'MichaelBrandonFalk/Gracenote-Lookup-Episodes'
NAME = 'Gracenote Episode Lookup'
APP_ID = 'gracenote-episode-lookup'
BUNDLE_ID = 'com.michaelbrandonfalk.gracenote-episode-lookup'
VERSION = re.compile(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)')
SHA256 = re.compile(r'[a-f0-9]{64}')
MAX_ZIP = 512 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def download(url, target, limit=MAX_ZIP):
    request = Request(url, headers={'User-Agent': 'Gracenote-Sweet-Suite-Release-Verifier'})
    count = 0
    with urlopen(request, timeout=60) as response, Path(target).open('wb') as stream:
        require(response.url.startswith('https://'), 'Download redirected away from HTTPS')
        while block := response.read(1024 * 1024):
            count += len(block)
            require(count <= limit, 'Release download exceeds size limit')
            stream.write(block)


def fetch_json(url, directory):
    target = Path(directory) / 'response.json'
    download(url, target, 2 * 1024 * 1024)
    return json.loads(target.read_bytes())


def public_latest_version():
    # Public Actions runner addresses can exhaust anonymous API quotas.
    # GitHub's public latest-release redirect does not need the API or a token.
    request = Request(f'https://github.com/{REPO}/releases/latest', method='HEAD',
                      headers={'User-Agent': 'Gracenote-Sweet-Suite-Release-Verifier'})
    with urlopen(request, timeout=60) as response:
        prefix = f'https://github.com/{REPO}/releases/tag/v'
        require(response.url.startswith(prefix), 'Unexpected latest release redirect')
        version = response.url[len(prefix):]
        require(VERSION.fullmatch(version), 'Latest public release version is invalid')
        return version


def release_version(release):
    tag = release.get('tag_name', '')
    require(isinstance(tag, str) and tag.startswith('v') and VERSION.fullmatch(tag[1:]),
            'Release needs a numeric vMAJOR.MINOR.PATCH tag')
    require(not release.get('draft') and not release.get('prerelease'), 'Release must be public and stable')
    return tag[1:]


def asset_url(version, filename):
    return f'https://github.com/{REPO}/releases/download/v{version}/{filename}'


def release_asset(release, filename, version):
    matches = [a for a in release['assets'] if a['name'] == filename]
    require(len(matches) == 1, f'Expected one published asset: {filename}')
    require(matches[0]['browser_download_url'] == asset_url(version, filename), 'Unexpected release asset URL')
    return matches[0]


def validate_metadata(metadata, version):
    filename = f'Gracenote_Episode_Lookup_v{version}_macOS_arm64.zip'
    require(metadata.get('version') == version and metadata.get('tag') == 'v' + version,
            'Release metadata version does not match the public tag')
    require(metadata.get('app') == NAME and metadata.get('platform') == 'macOS'
            and metadata.get('architecture') == 'arm64', 'Unexpected release application or platform')
    require(metadata.get('filename') == filename and metadata.get('download_url') == asset_url(version, filename),
            'Metadata must use the direct versioned release ZIP URL')
    require(isinstance(metadata.get('sha256'), str) and SHA256.fullmatch(metadata['sha256']),
            'Invalid release SHA-256')
    require(type(metadata.get('size_bytes')) is int and 0 < metadata['size_bytes'] <= MAX_ZIP,
            'Invalid release ZIP size')
    # Backfill the original releases without changing their immutable assets.
    legacy = tuple(map(int, version.split('.'))) < (2, 0, 3)
    bundle = f'{NAME} v{version}.app' if legacy else f'{NAME}.app'
    require(metadata.get('bundle_name', bundle) == bundle, 'Unexpected bundle filename in metadata')
    require(metadata.get('bundle_id', BUNDLE_ID) == BUNDLE_ID, 'Unexpected bundle ID in metadata')
    return bundle


def verify_zip(archive, metadata, version, published_asset):
    bundle = validate_metadata(metadata, version)
    data = Path(archive).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(digest == metadata['sha256'], 'Public ZIP checksum does not match release metadata')
    require(len(data) == metadata['size_bytes'] == published_asset['size'], 'Public ZIP size mismatch')
    if published_asset.get('digest'):
        require(published_asset['digest'] == 'sha256:' + digest, 'GitHub asset digest mismatch')
    with zipfile.ZipFile(archive) as zipped:
        require(sum(i.file_size for i in zipped.infolist()) <= 1024 * 1024 * 1024,
                'Unpacked release exceeds size limit')
        for item in zipped.infolist():
            path = PurePosixPath(item.filename)
            require(not path.is_absolute() and '..' not in path.parts and path.parts
                    and path.parts[0] == bundle, 'ZIP must contain exactly the expected app bundle')
            if stat.S_ISLNK(item.external_attr >> 16):
                target = zipped.read(item).decode('utf-8')
                resolved = posixpath.normpath(posixpath.join(str(path.parent), target))
                require(not target.startswith('/') and resolved.startswith(bundle + '/'),
                        'Bundle symlink escapes the app')
        info = plistlib.loads(zipped.read(bundle + '/Contents/Info.plist'))
    require(info.get('CFBundleIdentifier') == BUNDLE_ID, 'Packaged bundle ID mismatch')
    require(info.get('CFBundleShortVersionString') == version and info.get('CFBundleVersion') == version,
            'Packaged app version mismatch')
    require(info.get('LSMinimumSystemVersion') == '13.0', 'macOS 13+ requirement changed')
    expected_name = bundle[:-4]
    require(info.get('CFBundleName') == expected_name, 'Packaged bundle name mismatch')
    if tuple(map(int, version.split('.'))) >= (2, 0, 3):
        require(info.get('CFBundleDisplayName') == NAME, 'Packaged display name mismatch')
    require(info.get('CFBundleExecutable') == expected_name, 'Unexpected bundle executable')
    return bundle, digest


def verify_native(archive, bundle, directory):
    unpacked = Path(directory) / 'unpacked'
    subprocess.run(['ditto', '-x', '-k', str(archive), str(unpacked)], check=True)
    app = unpacked / bundle
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    with (app / 'Contents/Info.plist').open('rb') as stream:
        info = plistlib.load(stream)
    executable = app / 'Contents/MacOS' / info['CFBundleExecutable']
    arch = subprocess.check_output(['lipo', '-archs', str(executable)], text=True).strip()
    require(arch == 'arm64', 'Packaged app is not Apple Silicon arm64')
    # Verify metadata and signature without launching or removing quarantine.


def suite_manifest(metadata):
    return {'schemaVersion': 1, 'appId': APP_ID, 'name': NAME, 'downloads': [{
        'version': metadata['version'], 'os': 'macos', 'arch': 'arm64', 'format': 'zip',
        'url': metadata['download_url'], 'sha256': metadata['sha256'],
    }]}


def atomic_json(target, value):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as stream:
            temporary = stream.name
            json.dump(value, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, target)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--release', default='latest')
    parser.add_argument('--output', type=Path, default=Path('docs/sweet-suite-release.json'))
    args = parser.parse_args()
    require(args.release == 'latest' or
            (args.release.startswith('v') and VERSION.fullmatch(args.release[1:])), 'Invalid release selector')
    with tempfile.TemporaryDirectory(prefix='gracenote-suite-') as directory:
        api = f'https://api.github.com/repos/{REPO}/releases/'
        try:
            release = fetch_json(api + 'latest', directory)
            if args.release != 'latest':
                requested = fetch_json(api + 'tags/' + args.release, directory)
                # A delayed older workflow must not roll back a newer public feed.
                release = max([release, requested], key=lambda r: tuple(map(int, release_version(r).split('.'))))
            version = release_version(release)
        except HTTPError as exc:
            if exc.code not in (403, 429):
                raise
            version = public_latest_version()
            if args.release != 'latest':
                version = max([version, args.release[1:]], key=lambda v: tuple(map(int, v.split('.'))))
            release = None
            print('Anonymous API unavailable; verifying direct public release assets instead.')
        metadata_url = asset_url(version, f'release_v{version}.json')
        if release is not None:
            metadata_url = release_asset(release, f'release_v{version}.json', version)['browser_download_url']
        metadata = fetch_json(metadata_url, directory)
        validate_metadata(metadata, version)
        published_asset = (release_asset(release, metadata['filename'], version) if release is not None
                           else {'size': metadata['size_bytes']})
        checksum_file = Path(directory) / 'published.sha256'
        download(asset_url(version, metadata['filename'] + '.sha256'), checksum_file, 1024)
        require(checksum_file.read_text().split() == [metadata['sha256'], metadata['filename']],
                'Published checksum file does not match release metadata')
        archive = Path(directory) / metadata['filename']
        download(metadata['download_url'], archive)
        bundle, digest = verify_zip(archive, metadata, version, published_asset)
        verify_native(archive, bundle, directory)
        atomic_json(args.output, suite_manifest(metadata))
        print(f'Published ZIP verified: v{version} / {bundle} / {BUNDLE_ID} / SHA-256 {digest}')
        print(f'Sweet Suite manifest prepared: {args.output}')


if __name__ == '__main__':
    main()
