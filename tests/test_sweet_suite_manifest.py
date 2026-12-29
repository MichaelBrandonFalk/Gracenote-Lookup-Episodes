import hashlib
import json
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from urllib.error import HTTPError

from scripts.sweet_suite_manifest import (APP_ID, BUNDLE_ID, NAME, asset_url, main,
                                          suite_manifest, validate_metadata, verify_zip)


class SweetSuiteManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.archive = Path(self.temp.name) / 'app.zip'
        self.version = '2.0.3'
        self.info = dict(CFBundleIdentifier=BUNDLE_ID, CFBundleName=NAME, CFBundleDisplayName=NAME,
                         CFBundleShortVersionString=self.version, CFBundleVersion=self.version,
                         CFBundleExecutable=NAME, LSMinimumSystemVersion='13.0')
        self.build()

    def build(self, extra=None):
        with zipfile.ZipFile(self.archive, 'w') as zipped:
            zipped.writestr(NAME + '.app/Contents/Info.plist', plistlib.dumps(self.info))
            if extra:
                zipped.writestr(extra, 'unexpected')
        filename = f'Gracenote_Episode_Lookup_v{self.version}_macOS_arm64.zip'
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.metadata = dict(app=NAME, version=self.version, tag='v' + self.version, platform='macOS',
                             architecture='arm64', filename=filename, download_url=asset_url(self.version, filename),
                             sha256=digest, size_bytes=self.archive.stat().st_size,
                             bundle_name=NAME + '.app', bundle_id=BUNDLE_ID)
        self.asset = dict(size=self.archive.stat().st_size, digest='sha256:' + digest)

    def verify(self):
        return verify_zip(self.archive, self.metadata, self.version, self.asset)

    def test_verified_zip_generates_exact_suite_schema_and_stable_identity(self):
        self.assertEqual(self.verify(), (NAME + '.app', self.metadata['sha256']))
        manifest = suite_manifest(self.metadata)
        self.assertEqual(manifest, dict(schemaVersion=1, appId=APP_ID, name=NAME, downloads=[dict(
            version='2.0.3', os='macos', arch='arm64', format='zip',
            url=self.metadata['download_url'], sha256=self.metadata['sha256'])]))

    def test_rejects_different_published_zip_and_github_digest(self):
        self.archive.write_bytes(self.archive.read_bytes() + b'changed public bytes')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.verify()
        self.build()
        self.asset['digest'] = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.verify()

    def test_rejects_wrong_packaged_identity_version_and_requirements(self):
        for field, value in [('CFBundleIdentifier', 'different.app'), ('CFBundleShortVersionString', '2.0.2'),
                             ('CFBundleVersion', '2.0.2'), ('CFBundleDisplayName', 'Renamed'),
                             ('LSMinimumSystemVersion', '26.0')]:
            with self.subTest(field=field):
                original = self.info[field]
                self.info[field] = value
                self.build()
                with self.assertRaises(ValueError):
                    self.verify()
                self.info[field] = original

    def test_rejects_unversioned_untrusted_or_mismatched_metadata(self):
        for field, value in [('download_url', 'https://example.com/app.zip'), ('version', 'v2.0.3'),
                             ('sha256', 'bad'), ('bundle_id', 'other.app'), ('architecture', 'x64')]:
            with self.subTest(field=field):
                metadata = {**self.metadata, field: value}
                with self.assertRaises(ValueError):
                    validate_metadata(metadata, self.version)

    def test_rejects_zip_traversal_and_extra_app_bundle(self):
        for extra in ['../escape', '/absolute', 'Other.app/Contents/Info.plist']:
            with self.subTest(extra=extra):
                self.build(extra)
                with self.assertRaisesRegex(ValueError, 'exactly the expected app'):
                    self.verify()

    def test_failed_verification_leaves_previous_manifest_untouched(self):
        output = Path(self.temp.name) / 'sweet-suite-release.json'
        output.write_text('previous verified manifest')
        release = dict(tag_name='v' + self.version, draft=False, prerelease=False, assets=[
            dict(name=f'release_v{self.version}.json', browser_download_url=asset_url(self.version, f'release_v{self.version}.json')),
            dict(name=self.metadata['filename'], browser_download_url=self.metadata['download_url'], **self.asset)])
        def bad_download(url, target, *args):
            Path(target).write_bytes((self.metadata['sha256'] + '  ' + self.metadata['filename']).encode()
                                     if url.endswith('.sha256') else b'corrupt public zip')
        with patch('sys.argv', ['sweet_suite_manifest.py', '--output', str(output)]):
            with patch('scripts.sweet_suite_manifest.fetch_json', side_effect=[release, self.metadata]):
                with patch('scripts.sweet_suite_manifest.download', side_effect=bad_download):
                    with self.assertRaisesRegex(ValueError, 'checksum'):
                        main()
        self.assertEqual(output.read_text(), 'previous verified manifest')

    def test_rate_limited_api_still_verifies_direct_public_assets(self):
        output = Path(self.temp.name) / 'suite.json'
        def copy_download(url, target, *args):
            if url.endswith('.sha256'):
                Path(target).write_text(self.metadata['sha256'] + '  ' + self.metadata['filename'])
            else:
                Path(target).write_bytes(self.archive.read_bytes())
        error = HTTPError('https://api.github.com', 403, 'rate limit', {}, None)
        with patch('sys.argv', ['sweet_suite_manifest.py', '--output', str(output)]):
            with patch('scripts.sweet_suite_manifest.fetch_json', side_effect=[error, self.metadata]):
                with patch('scripts.sweet_suite_manifest.public_latest_version', return_value=self.version):
                    with patch('scripts.sweet_suite_manifest.download', side_effect=copy_download):
                        with patch('scripts.sweet_suite_manifest.verify_native') as native:
                            main()
        native.assert_called_once()
        self.assertEqual(json.loads(output.read_text())['downloads'][0]['sha256'], self.metadata['sha256'])

    def test_upgrade_keeps_existing_keychain_namespace(self):
        from gracenote_lookup.credentials import ACCOUNT, SERVICE
        self.assertEqual(SERVICE, BUNDLE_ID)
        self.assertEqual(ACCOUNT, 'gracenote-view-sign-in')


if __name__ == '__main__':
    unittest.main()
