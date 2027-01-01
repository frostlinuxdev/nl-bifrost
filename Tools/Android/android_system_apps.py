"""The standard system apps of the pinned LineageOS image, provisioned at the image's own paths.

An Android device has these packages, and apps look them up by name, by UID and in the package list. Taken are all of
/system/app and /system/priv-app except the ones that serve hardware this profile reports as absent (phone radio, SIM,
NFC, Bluetooth, webcam mode) and factory diagnostics. ManagedLauncher registers them from INDEX without parsing them;
FrameworkPackages does not offer their components to implicit Intents, because no session runs them.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from android_media import digest, dump

INDEX = "system/etc/bifrost/system-apps.json"
# package: (directory below /system, UID, SHA-256 of its APK). Packages that share a user ID share a UID: the platform's
# fixed one (1000 system, 1073 network stack, 2000 shell) or one of the IDs that android_sessions reserves for this table.
APPS = {
    "android.ext.shared": ("app/ExtShared", 19907,
        "576861ca53a555a6689083775a3ff8ee1842d01db066aa74e9439bcb28a35c00"),
    "com.android.avatarpicker": ("priv-app/AvatarPicker", 19914,
        "8ba27759e31555c1e797e8abf363323218832c672b750b1506ae0411cf5a6108"),
    "com.android.backupconfirm": ("priv-app/BackupRestoreConfirmation", 19915,
        "7b3762cd98e52d412a75c9bed71117ed98362ca0a390ae6f113d88192ccbf670"),
    "com.android.bips": ("priv-app/BuiltInPrintService", 19917,
        "74aa37a1e493c166867442031fa9018cc17363c117578d87850c784955cc5245"),
    "com.android.bookmarkprovider": ("app/BookmarkProvider", 19901,
        "b6a60dd52f6b8cfaeae6a1a44f7bff3f91a4f2a3bd09ddf6a1c98749ed6da12f"),
    "com.android.cameraextensions": ("app/CameraExtensionsProxy", 19902,
        "cca07bb905ac691d690046a016dfc284467b118fddbc2885f5de6e7918d4f42f"),
    "com.android.captiveportallogin": ("app/CaptivePortalLogin", 19903,
        "795f20488d9330daa1ee952322247e879b753ce6acbf7a742230b5bf9d051b4a"),
    "com.android.certinstaller": ("app/CertInstaller", 19904,
        "3512ec90f657358513a5e40258aa899625e15e557a62bf2ef538c2ac4ed88fd4"),
    "com.android.companiondevicemanager": ("app/CompanionDeviceManager", 19905,
        "5b7b9e64ee3bfa5c4a3200764b7506939a2a6ac95c6376f70c7ef6c45388f26a"),
    "com.android.credentialmanager": ("priv-app/CredentialManager", 19919,
        "f3fcf906b513173579374262ab7bf5f11e02357abe0b5b548b32147a7a7a6c0d"),
    "com.android.documentsui": ("priv-app/DocumentsUI", 19920,
        "77e8fce66aedcba281b4851e4ca675fcb8e39a6a8e9ca4f4164de2ec6cca977b"),
    "com.android.dreams.basic": ("app/BasicDreams", 19900,
        "95ac3fa8c229b6885430ced603477bcf4dc24d918520a1b523eb230a0e5b747e"),
    "com.android.dynsystem": ("priv-app/DynamicSystemInstallationService", 1000,
        "8092b6f8a6ee5c5968c76859499bd4fba5a47075c777bff1734a5064870ffad3"),
    "com.android.egg": ("app/EasterEgg", 19906,
        "fb476b79d04f19d0372b5b6a72005c80f838808355bbea7bad96378354cb6a2a"),
    "com.android.externalstorage": ("priv-app/ExternalStorageProvider", 19922,
        "e2dd915492c9c1f3efa4e2acb0391249b169742d911390e4332be74e110e1a1d"),
    "com.android.htmlviewer": ("app/HTMLViewer", 19908,
        "32bb92b1dd0c8f707dc0d0e41a5a90302c7ef7e71f102a692dab227420f75989"),
    "com.android.inputdevices": ("priv-app/InputDevices", 1000,
        "7c250cb6ada69800e6b79128d9419f3edd9df76f4135350f79d1dfc0a9705272"),
    "com.android.intentresolver": ("priv-app/IntentResolver", 19923,
        "853cc42ed9a60843fddb118c98ac3442dcf95db60565e1af5fcecdfd161a715c"),
    "com.android.keychain": ("app/KeyChain", 1000,
        "54d741546f712521caa71bf71dde24ae1756eba1acef458a8102dcb3d1c9397d"),
    "com.android.localtransport": ("priv-app/LocalTransport", 1000,
        "6028ef75c9fcfa574f4b9ff97d4aaa98df53874c2d0f08511c618f2ad741e7ff"),
    "com.android.location.fused": ("priv-app/FusedLocation", 1000,
        "47091b730a4576472ae7d4d4aa0627f6e368de4ad3bf0793e917bf25730428bb"),
    "com.android.managedprovisioning": ("priv-app/ManagedProvisioning", 19925,
        "6900e3102dc5ef38996f5c221bae8a6fc2a4998fb723b29ba77299e123c10e1a"),
    "com.android.mtp": ("priv-app/MtpService", 19921,
        "8fb9a910e26aeac4c4d24ccb17fce535e6f9f6514bf171882bc8caf2de8ef240"),
    "com.android.networkstack": ("priv-app/NetworkStack", 1073,
        "05fffaa4898077df9d5cf6541939a5f44aac812a8fa319095de5d08a434cf53f"),
    "com.android.packageinstaller": ("priv-app/PackageInstaller", 19926,
        "a28e7051c87056c8edd90171a4b5825b946dc26e6f704e53ba846c26067cf297"),
    "com.android.pacprocessor": ("app/PacProcessor", 19909,
        "52c1ac7439ddf5965eba9f52d87dc67a43190ea3cc8da640c31d4867bfcd74d8"),
    "com.android.printservice.recommendation": ("app/PrintRecommendationService", 19911,
        "b65ad606bd219af3cc4c9e9bc348752e31af47b93e34c5657172bfbadd042156"),
    "com.android.printspooler": ("app/PrintSpooler", 19912,
        "991ea31a5ddd42ecfca8166af67ac1ec9c2aa9ea0c97af8c0485701fdf4dfa23"),
    "com.android.providers.blockednumber": ("priv-app/BlockedNumberProvider", 19916,
        "6b878dd9eb95e4a7c6ea18ea219d73b5336c437ac5573a9061f29146dd11eeb0"),
    "com.android.providers.calendar": ("priv-app/CalendarProvider", 19918,
        "b9a289f965110221bf07e869e5e87c1b2b5652b3fc633cc92bd4eea68dac9dd4"),
    "com.android.providers.contactkeys": ("priv-app/E2eeContactKeysProvider", 19916,
        "aa8d83a55b2b2b0ade9001290b0f16e78a4a687484834a7529c15497de3d4318"),
    "com.android.providers.contacts": ("priv-app/ContactsProvider", 19916,
        "1860cad8fa7cb30cf57309d828a2c7099b51b2314e3f7a96a7745a2dc2bcea1f"),
    "com.android.providers.downloads": ("priv-app/DownloadProvider", 19921,
        "9d85ec5e4b41582fee3bd0ca8b59ba0916f463fe464067085f669d9e4d46a557"),
    "com.android.providers.downloads.ui": ("priv-app/DownloadProviderUi", 19921,
        "f201e5953cb77ac76fb4dbb21f19d574e7c9fcdaaa7907f15e650bc54ca818de"),
    "com.android.providers.media": ("priv-app/MediaProviderLegacy", 19921,
        "964a1e4168e0d03af137c4e72c53fd518add9de5f49d3be0ea329f845dee188f"),
    "com.android.providers.partnerbookmarks": ("app/PartnerBookmarksProvider", 19910,
        "a9f5b10d76ebca8bece4b09f7a31ae04faf3ed20eeda9585e32121017d8a83cb"),
    "com.android.providers.settings": ("priv-app/SettingsProvider", 1000,
        "928dd52e0900d48ae95a26958358c5826aea6fd8195b84fa18f5240e0a7d6b2c"),
    "com.android.providers.userdictionary": ("priv-app/UserDictionaryProvider", 19916,
        "1fe6310c2ef63074b5b9188644d9881af8d086320c2063ab5ff5ffa74317f84f"),
    "com.android.proxyhandler": ("priv-app/ProxyHandler", 19927,
        "3d15bf60509a7eb14ad9903fcc0e8c294688ae9d65092a914a782e70b9e3f6f7"),
    "com.android.sharedstoragebackup": ("priv-app/SharedStorageBackup", 19928,
        "5408d4c22b807f0986aa1dde6ee3a29bf6f1cb60da6c62518fa73f76e8726823"),
    "com.android.shell": ("priv-app/Shell", 2000,
        "12881e35620dcdc525f695afa176b5c068ea92b0a75a3d19cf010172ef1bbcdb"),
    "com.android.soundpicker": ("priv-app/SoundPicker", 19921,
        "1fb78eb7f64908b8f7cb1d140549932941479e74fe1e6e2b2f69b4e8386858bf"),
    "com.android.statementservice": ("priv-app/StatementService", 19929,
        "8b1bbb73087ef7d7f7cf93c5ca1845d123f4195e1476b591b1f9d24f017e4cc0"),
    "com.android.vpndialogs": ("priv-app/VpnDialogs", 19930,
        "811f944c080415662110b5a31b7bbae840906b333b9061e58b18de1c6229cf2b"),
    "com.android.wallpaper.livepicker": ("priv-app/LiveWallpapersPicker", 19924,
        "232c3bfb2a75f24d8e7012087862a34daa4bfad4b406ef092e2c2240943cf97d"),
    "com.android.wallpaperbackup": ("app/WallpaperBackup", 19913,
        "4e0237bdb4d244809f612bdca5927b9345c01c39781499a1bc661194666aa8f6"),
}
# IDs from 19900 up to microG's, kept free for this table.
RESERVED_IDS = frozenset(range(19900, 19998))


def apk(directory):
    return f"system/{directory}/{directory.rsplit('/', 1)[1]}.apk"


def index():
    entries = [{"package": name, "path": "/" + apk(directory), "uid": uid}
               for name, (directory, uid, _) in sorted(APPS.items())]
    return (json.dumps(entries, indent=1) + "\n").encode()


def inventory():
    files = {apk(directory): {"sha256": pin, "executable": False} for directory, _, pin in APPS.values()}
    return {**files, INDEX: {"sha256": hashlib.sha256(index()).hexdigest(), "executable": False}}


def without(files):
    """A runtime's file list without the system apps, which are added after its image pin."""
    result = dict(files)
    for name, expected in inventory().items():
        if name in result and result.pop(name) != expected:
            raise ValueError(f"Modified system app: {name}")
    return result


def protect(root):
    """Make the APKs read-only: ART refuses dex that a process could write."""
    for directory, _, _ in APPS.values():
        path = root / apk(directory)
        if path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o222:
            path.chmod(0o444)


def install(root, image):
    """Add the apps and their index to a runtime, verified against the pins."""
    missing = []
    for name, expected in inventory().items():
        target = root / name
        if target.exists() or target.is_symlink():
            if target.is_symlink() or not target.is_file() or digest(target) != expected["sha256"]:
                raise ValueError(f"Modified system app: {name}")
        elif name != INDEX:
            missing.append(name)
    if missing:
        with tempfile.TemporaryDirectory(prefix=".android-apps-") as directory:
            staged = Path(directory) / "app.apk"
            system, _ = image.unpack()
            for name in missing:
                dump(system, "/" + name, staged)
                if digest(staged) != inventory()[name]["sha256"]:
                    raise ValueError(f"/{name} differs from the pinned image")
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(staged, root / name)
    protect(root)
    target = root / INDEX
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(index())
