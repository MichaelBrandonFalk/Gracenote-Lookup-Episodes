#!/usr/bin/env node
// Exercise the real Sweet Suite installer in temporary Applications folders.
// Never launch the quarantined apps or access the user's actual app/settings.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');

async function main() {
  const [suiteRoot, manifestFile, archive, previousArchive] = process.argv.slice(2).map(p => path.resolve(p));
  assert.equal(process.platform, 'darwin', 'Run package installation checks on macOS');
  assert.ok(suiteRoot && manifestFile && archive && previousArchive,
    'Usage: node scripts/check_sweet_suite_install.cjs SUITE_ROOT MANIFEST NEW_ZIP PREVIOUS_ZIP');
  const { installMacRelease } = require(path.join(suiteRoot, 'desktop/install.cjs'));
  const { readMacBundle, matchInventory } = require(path.join(suiteRoot, 'desktop/discovery.cjs'));
  const { releaseSources, projectRelease, releaseForApp } = require(path.join(suiteRoot, 'desktop/releases.cjs'));
  const catalog = require(path.join(suiteRoot, 'desktop/catalog.json'));
  const suiteVersion = require(path.join(suiteRoot, 'desktop/package.json')).version;
  const entry = catalog.find(e => e.id === 'gracenote-episode-lookup');
  assert.ok(entry && typeof releaseSources === 'function' && releaseSources(catalog).includes(entry),
    'The bundled Suite catalog/update scan must include Gracenote; upgrade to Suite 1.4.13 or newer');
  assert.equal(entry.name, 'Gracenote Episode Lookup');
  assert.equal(entry.macBundleId, 'com.michaelbrandonfalk.gracenote-episode-lookup');
  assert.equal(entry.manifestRequired, true);
  const manifest = JSON.parse(await fs.readFile(manifestFile, 'utf8'));
  const release = await projectRelease(entry, 'mac', 'arm64', async url => {
    assert.equal(String(url), new URL('sweet-suite-release.json', entry.site).href);
    return new Response(JSON.stringify(manifest));
  });
  const selected = releaseForApp(entry, release, 'mac', 'arm64');
  assert.equal(selected.version, manifest.downloads[0].version);
  assert.equal(releaseForApp(entry, release, 'mac', 'x64').asset, null);
  assert.equal(createHash('sha256').update(await fs.readFile(archive)).digest('hex'), selected.asset.sha256);
  const previousVersion = /_v(\d+\.\d+\.\d+)_macOS_arm64\.zip$/.exec(previousArchive)?.[1];
  assert.ok(previousVersion, 'Previous archive needs an explicit version');
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'gracenote-suite-install-'));
  const bundleId = 'com.michaelbrandonfalk.gracenote-episode-lookup';
  function quarantined(bundle) {
    return /Mikeys Sweet Suite/.test(execFileSync('/usr/bin/xattr',
      ['-p', 'com.apple.quarantine', bundle], { encoding: 'utf8' }));
  }
  try {
    const freshApps = path.join(root, 'fresh/Applications');
    const upgradeApps = path.join(root, 'upgrade/Applications');
    await fs.mkdir(freshApps, { recursive: true });
    await fs.mkdir(upgradeApps, { recursive: true });
    const freshPath = await installMacRelease(archive, entry, selected.version, null, freshApps);
    const fresh = await readMacBundle(freshPath);
    assert.equal(path.basename(freshPath), 'Gracenote Episode Lookup.app');
    assert.equal(fresh.identifier, bundleId);
    assert.equal(fresh.version, selected.version);
    assert.equal(fresh.displayName, entry.name);
    assert.ok(quarantined(freshPath));
    assert.equal(matchInventory([fresh], catalog, 'mac')[entry.id].version, selected.version);

    const oldPath = await installMacRelease(previousArchive, entry, previousVersion, null, upgradeApps);
    const old = await readMacBundle(oldPath);
    const installed = matchInventory([old], catalog, 'mac')[entry.id];
    const upgradedPath = await installMacRelease(archive, entry, selected.version, installed, upgradeApps);
    const upgraded = await readMacBundle(upgradedPath);
    assert.equal(upgradedPath, oldPath);
    assert.equal(upgraded.identifier, bundleId);
    assert.equal(upgraded.version, selected.version);
    assert.equal(upgraded.displayName, entry.name);
    assert.ok(quarantined(upgradedPath));
    console.log(JSON.stringify({ suiteVersion, manifestAccepted: true, intelExcluded: true,
      freshInstall: { passed: true, bundleName: path.basename(freshPath), ...fresh, quarantinePreserved: true },
      legacyUpgrade: { passed: true, from: previousVersion, to: upgraded.version,
        samePath: true, retainedFilename: path.basename(upgradedPath), bundleId, quarantinePreserved: true },
      normalFinderLaunch: 'unverified', actualUserKeychainAccess: 'unverified',
      authenticatedChromeLookup: 'unverified',
    }, null, 2));
  } finally {
    await fs.rm(root, { recursive: true, force: true });
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
