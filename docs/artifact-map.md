# Android artifact map: SMS, call log, images, web history

Issue: #4. Used by #6 and #12.

## Purpose and method

This map tells the tool **where** each artifact lives, **which access** is needed
to reach it, and **which source** says so.

The map is built from documentation and published forensic sources first, not from
exploring a device. Reasons:

- **Non-intrusive.** No commands are run on a device to find the paths, so the
  mapping itself leaves no traces on evidence.
- **Reproducible.** Anyone can re-check every row by reading the cited source.
- **Current.** The AOSP sources cited are the current `main` branch, which is
  closer to new Android versions than older textbooks.

Limits of this approach are listed in [Gaps and vendor differences](#gaps-and-vendor-differences).
Paths should still be **confirmed on the test device or emulator** before #12
hard-codes them, using read-only commands only.

Sources were read on 2026-12-18. `[Sx]` refers to the [Sources](#sources) list.

## Notation

| Term | Meaning |
|---|---|
| `/data/data/<pkg>` | Same as `/data/user/0/<pkg>`. Credential-encrypted (CE) storage: only readable after the user has unlocked the phone once after boot [S8, S9]. |
| `/data/user_de/0/<pkg>` | Device-encrypted (DE) storage, used by "direct boot aware" apps since Android 7 [S8, S9]. |
| `/sdcard` | Same as `/storage/emulated/0`. Shared ("external") storage. |
| **Root** | Needs root (or a full file system extraction). |
| **ADB** | Reachable over ADB **without root**, as the `shell` user. |
| `-wal`, `-journal`, `-shm` | SQLite side files. Recent data can sit in the `-wal` file before it is written into the main database. Always collect them together with the database (ALEAPP matches `History*`, `mmssms*` etc. for this reason [S18]). |

## Summary table

| Artifact | Path on device | File / DB | Main tables | Root | ADB without root | Sources |
|---|---|---|---|---|---|---|
| SMS / MMS (system store) | Android 7+: `/data/user_de/0/com.android.providers.telephony/databases/` · Before 7: `/data/data/com.android.providers.telephony/databases/` | `mmssms.db` | `sms`, `pdu` (MMS), `part`, `addr`, `threads`, `canonical_addresses` | Yes (file) | Yes, via content provider `content://sms`, `content://mms`, `content://mms-sms/` | S1, S2, S3, S13, S14, S17, S18 |
| SMS / MMS / RCS (Google Messages app) | `/data/data/com.google.android.apps.messaging/databases/` | `bugle_db` | `conversations`, `messages`, `parts`, `participants` | Yes | **No** (app-private, no public provider) | S17, S18 |
| Call log | Android 7+: `/data/data/com.android.providers.contacts/databases/` · Before 7: same folder, inside `contacts2.db` | `calllog.db` | `calls`, `voicemail_status` | Yes (file) | Yes, via content provider `content://call_log/calls` | S1, S4, S5, S17, S18 |
| Call log, shadow copy | `/data/user_de/0/com.android.providers.contacts/databases/` | `calllog_shadow.db` | `calls` | Yes | No (provider needs `INTERACT_ACROSS_USERS`) | S4, S5 |
| Images (files) | `/sdcard/DCIM/` (camera), `/sdcard/Pictures/` (incl. screenshots on many devices), `/sdcard/Download/`, messaging app folders | JPEG/HEIC/PNG files | n/a | Yes | Yes, file copy with `adb pull` | S1, S10, S11 |
| Images (index / metadata) | Android 11+: `/data/data/com.google.android.providers.media.module/databases/` (Google builds) or `com.android.providers.media.module` (AOSP) · Before 11: `/data/data/com.android.providers.media/databases/` | `external.db` | `files` | Yes (file) | Yes, via content provider `content://media/external/images/media` | S1, S6, S11 |
| Web history, Chrome | `/data/data/com.android.chrome/app_chrome/Default/` | `History` | `urls`, `visits`, `visit_source`, `keyword_search_terms`, `downloads` | Yes | **No** | S7, S12, S18 |
| Web history, Samsung Internet | `/data/data/com.sec.android.app.sbrowser/app_sbrowser/Default/` | `History` | Chromium schema (as Chrome) | Yes | **No** | S18 |
| Web history, in-app WebView | `/data/data/<app>/app_webview/Default/` | `History` | Chromium schema | Yes | **No** | S18 |

## Notes per artifact

### SMS / MMS

- The Telephony provider app sets `defaultToDeviceProtectedStorage="true"` and
  `directBootAware="true"` [S2]. Its databases therefore live in DE storage
  (`/data/user_de/0/...`) on Android 7 and later. Older textbooks and blogs give
  `/data/data/...` [S17]; both are listed above.
- The database file name `mmssms.db` and the tables `sms`, `pdu`, `part`, `addr`
  are defined in `MmsSmsDatabaseHelper.java` [S3]. ALEAPP's parser also uses
  `threads` and `canonical_addresses` [S18].
- MMS attachments: rows in `part` point to files (column `_data`) in the provider's
  `app_parts` folder. Collect them if MMS content is in scope. *(Path inferred from
  the schema; confirm on the test device.)*
- **ADB without root:** the providers `sms`, `mms` and `mms-sms` require
  `READ_SMS` [S2], and the AOSP `shell` user holds `READ_SMS` [S1]. So
  `adb shell content query --uri content://sms` should work without root.
- Since Android 4.4 only the **default SMS app** may write to the provider, and it
  is responsible for writing messages there [S13, S14]. Google Messages as
  default app therefore writes SMS/MMS to `mmssms.db` as well as `bugle_db`.

### Google Messages (`bugle_db`)

- Path and tables from Magnet Forensics [S17] and ALEAPP [S18].
- **RCS ("chat") messages:** RCS is not SMS/MMS, so the Telephony provider
  contract [S14] does not cover it. Published forensic sources point to
  `bugle_db` for Google Messages content [S17, S18]. Whether RCS messages ever
  appear in `mmssms.db` is **not documented by Google**. Treat RCS as
  "root only" until shown otherwise.
- Consequence for the tool: without root, the tool gets SMS/MMS but **likely
  misses RCS**. This must be stated as a limitation.

### Call log

- `CallLogDatabaseHelper.java` defines `calllog.db` (CE storage) and
  `calllog_shadow.db`, which is created through
  `createDeviceProtectedStorageContext()` (DE storage) [S5].
- Before Android 7 the `calls` table was in `contacts2.db`. Magnet notes the
  call log storage "changed in Android 7 and 8" [S17]. *(The exact first version
  of `calllog.db` is from forensic literature, not from an official changelog.)*
- **ADB without root:** `content://call_log/calls` requires `READ_CALL_LOG` [S4],
  which the `shell` user holds [S1].
- Vendor variants seen by ALEAPP: `com.samsung.android.providers.contacts/databases/calllog.db`
  and a `calls.db` on some builds [S18].

### Images

- Camera photos are written to shared storage under `DCIM/`; other images under
  `Pictures/`, `Download/` and app folders. Shared storage is what scoped storage
  (Android 10/11) regulates for **apps** [S10, S11].
- Scoped storage limits apps, not the `shell` user directly. The AOSP `shell`
  user holds `READ_EXTERNAL_STORAGE` and `MANAGE_EXTERNAL_STORAGE` [S1], so
  `adb pull /sdcard/DCIM/...` should work without root.
- **Android 11+:** apps can no longer read other apps' `Android/data/` folders
  [S10]. Whether `shell` can list `Android/data/` differs between versions and
  vendors. Do not rely on it.
- MediaStore (`external.db`, table `files`) holds metadata such as path, size,
  dates, MIME type and owner app [S6]. Since Android 11 MediaProvider is a
  Mainline module with package `com.android.providers.media.module` in AOSP [S6].
  Google builds rename it to `com.google.android.providers.media.module`
  *(from ALEAPP/forensic practice, not official docs — verify)*.
- Image files carry EXIF metadata (time, sometimes GPS). Copying with `adb pull`
  keeps file content intact, so a SHA-256 of the file is comparable to a
  full-image extraction. File system timestamps on the copy are **not** the
  originals; record them from `stat`/MediaStore before or during collection.

### Web history

- Chrome's `History` database uses the Chromium schema: `urls`, `visits`,
  `visit_source`, `keyword_search_terms` are created in Chromium's history code [S7].
- **Timestamps** are microseconds since 1601-01-01 UTC ("WebKit/Windows epoch") [S7].
  Convert with `unix_seconds = value / 1_000_000 - 11_644_473_600`.
- Samsung Internet and in-app WebViews use the same schema under their own folders [S18].
- **ADB without root: not reachable.** The data is app-private, there is no
  public content provider, and `adb backup` excludes app data for apps targeting
  Android 12+ unless the app is debuggable [S12].
- Consequence for the tool: web history is "root only". Without root the tool
  must say so in its log instead of silently skipping it.

## Differences between Android versions

| Version | Change | Effect on this map | Source |
|---|---|---|---|
| 4.4 (KitKat) | Default SMS app concept; only it writes to the SMS provider | Third-party SMS apps keep their own databases too | S13 |
| 7 (Nougat) | File-based encryption and Direct Boot; CE vs DE storage | `mmssms.db` moves to `/data/user_de/0/...`; call log split into `calllog.db` + `calllog_shadow.db` | S2, S5, S8, S9, S17 |
| 10 | Scoped storage introduced (opt-out possible) | Affects apps, not shell | S11 |
| 11 | Scoped storage enforced; `Android/data` closed to other apps; MediaProvider becomes a Mainline module | New package name for MediaStore DB | S6, S10, S11 |
| 12 | `adb backup` excludes app data for apps targeting API 31+ | No non-root route to Chrome history or `bugle_db` | S12 |

## Gaps and vendor differences

Documented honestly so the report can discuss them:

1. **AOSP is not what ships.** The sources describe AOSP. Samsung, Xiaomi etc.
   can rename packages (e.g. Samsung's contacts provider [S18]) or change the
   `shell` permissions. Every path must be confirmed on the actual test device.
2. **No official file path documentation.** Google documents the content provider
   APIs [S14] and storage rules [S8–S11], not the on-disk paths. Paths come from
   AOSP source code and forensic tools/blogs. Source code is primary evidence but
   not a "documented contract", so it can change between releases.
3. **RCS storage** is not officially documented (see above).
4. **Content provider output is a logical view.** `content query` returns rows as
   text through the operating system, not the database file. Deleted rows,
   SQLite free pages and `-wal` content are not included. This is a different
   kind of copy than a file or full-image extraction (relevant for ISO/IEC 27037
   and the comparison in #6).
5. **Peer-reviewed sources:** this version cites official docs, AOSP/Chromium
   source, NIST, SWGDE, a vendor blog and an open-source tool. No peer-reviewed
   paper has been verified yet for the exact paths. Suggestion: search
   *Forensic Science International: Digital Investigation* and DFRWS proceedings
   for Android SMS/Chrome/Google Messages studies and add them here.
6. **NIST SP 800-101r1 (2014)** and **SWGDE 18-F-003** give method (logical vs
   file system vs physical acquisition, preservation) rather than paths [S15, S16].
   They support the acquisition levels in this map, not the individual paths.

## Verification on the test device

Done 2026-12-18, 09:37–10:29 (CET), by Karin. Device: **Samsung Galaxy A15
(SM-A155F), Android 16 (SDK 36)**, ADB as `uid=2000(shell)`, no root.
Every command was logged with a PowerShell transcript (kept outside the repo).
Verification commands only read. Loading test data changed the device and is
marked as *preparation*.

### Result per artifact

| Artifact | Expected (map) | Observed | Match |
|---|---|---|---|
| SMS via `content://sms` | Readable without root | Readable (empty before test data, 7 rows after) | ✅ |
| `mmssms.db` folder in `/data/user_de/0/...` | Root only | `Permission denied` | ✅ |
| Default SMS app | (any) | `com.google.android.apps.messaging` | info |
| Call log via `content://call_log/calls` | Readable without root | Readable, 6 rows match `ground_truth.json` | ✅ |
| Call log package `com.android.providers.contacts` | AOSP name | `No such file or directory`; device has `com.samsung.android.providers.contacts` | ❌ vendor |
| Images in `/sdcard/DCIM` | Readable without root | Listed with `ls -la`; SHA-256 of 3 test files identical to `ground_truth.json` | ✅ |
| Screenshots location | `Pictures/` on many devices | `DCIM/Screenshots/` | ❌ vendor |
| MediaStore via `content://media/external/images/media` | Readable without root | 12 rows incl. test image and camera photos | ✅ |
| MediaStore package | `com.google.android.providers.media.module` | Present, plus `com.android.providers.media` and `com.samsung.android.providers.media` | ⚠️ which one holds `external.db` not confirmed (root needed) |
| `/sdcard/Android/data/` | "Do not rely on it" | Listable by shell (shell is in group `ext_data_rw`) | ⚠️ readable on this device |
| Chrome `History` | Root only | `Permission denied` | ✅ |
| Chrome folder in `Android/data` | No history there | Only `files/` (dated 2026-04-05) | ✅ |
| Samsung Internet `History` | Root only | `Permission denied` | ✅ |
| Google Messages `bugle_db` | Root only | `Permission denied` | ✅ |

### Other observations

- **The shell user cannot write SMS by default.** `content insert --uri content://sms`
  returned no error, but no row was written. The shell holds `WRITE_SMS` [S1], but
  the AppOps check for non-default SMS apps blocked it [S13]. Test data was loaded
  after a temporary `appops set com.android.shell WRITE_SMS allow`, reset to
  `default` afterwards. This supports integrity: messages cannot be added over ADB
  without an explicit, visible change of settings.
- **The shell user can write the call log** (`WRITE_CALL_LOG` [S1]) without extra steps.
- **Three different times for one image:** filename/EXIF 2026-12-12 15:30, file
  modification time 2026-12-15 09:56, MediaStore `date_added` 2026-12-15 12:34.
  The time depends on where it is read.
- **Samsung "Auto Blocker" / USB connection** can drop ADB access; the device had
  to be reconnected once during the session.
- **Test data deviates from `ground_truth.json`:** only **7 of 8 SMS** were loaded.
  The SMS from +46701740609 with special characters (`åäö ÅÄÖ & <tag> "quotes"`)
  was left out on purpose (Karin's decision, 2026-12-18), because PowerShell
  quoting made it unreliable to insert. Expect 7 SMS when comparing acquisitions.
- **Extra files:** `sms.xml`, `calls.xml` and `contacts.vcf` (import files) remain in
  `/sdcard/Download/`. They are not in `ground_truth.json`.

### Commands used (read-only)

```powershell
adb -s <serial> shell getprop ro.build.version.release
adb -s <serial> shell id
adb -s <serial> shell cmd role get-role-holders android.app.role.SMS
adb -s <serial> shell content query --uri content://sms --projection _id:address:date
adb -s <serial> shell content query --uri content://call_log/calls --projection _id:number:type:date
adb -s <serial> shell content query --uri content://media/external/images/media --projection _id:_data:date_added
adb -s <serial> shell ls -la /sdcard/DCIM/
adb -s <serial> shell sha256sum /sdcard/DCIM/IMG_20261212_153000.jpg
adb -s <serial> shell ls /data/data/com.android.chrome/app_chrome/Default/
adb -s <serial> shell pm list packages
```

Always pass `-s <serial>`: during the session a second device briefly appeared and
commands without `-s` failed.

### Consequences for the tool (#12)

- Use the **content provider URIs**, not package paths, for SMS, call log and
  MediaStore. They worked unchanged on Samsung, where the package names differ.
- Treat Chrome, Samsung Internet and Google Messages (RCS) as **root only** and
  log them as "not acquired" when there is no root.

## Sources

AOSP and Chromium files were read from the `main` branch of the official GitHub
mirrors (`github.com/aosp-mirror`, `github.com/chromium/chromium`) on 2026-12-18.

- **S1** AOSP, `frameworks/base/packages/Shell/AndroidManifest.xml` (permissions of the `shell` user: `READ_SMS`, `READ_CALL_LOG`, `READ_EXTERNAL_STORAGE`, `MANAGE_EXTERNAL_STORAGE`). https://github.com/aosp-mirror/platform_frameworks_base/blob/main/packages/Shell/AndroidManifest.xml
- **S2** AOSP, `packages/providers/TelephonyProvider/AndroidManifest.xml` (`defaultToDeviceProtectedStorage`, `sms`/`mms` providers, `READ_SMS`). https://github.com/aosp-mirror/platform_packages_providers_telephonyprovider/blob/main/AndroidManifest.xml
- **S3** AOSP, `MmsSmsDatabaseHelper.java` (`mmssms.db`, tables). https://github.com/aosp-mirror/platform_packages_providers_telephonyprovider/blob/main/src/com/android/providers/telephony/MmsSmsDatabaseHelper.java
- **S4** AOSP, `packages/providers/ContactsProvider/AndroidManifest.xml` (`call_log`, `call_log_shadow`, permissions). https://github.com/aosp-mirror/platform_packages_providers_contactsprovider/blob/main/AndroidManifest.xml
- **S5** AOSP, `CallLogDatabaseHelper.java` (`calllog.db`, `calllog_shadow.db`, `calls`). https://github.com/aosp-mirror/platform_packages_providers_contactsprovider/blob/main/src/com/android/providers/contacts/CallLogDatabaseHelper.java
- **S6** AOSP, MediaProvider `DatabaseHelper.java` (`external.db`, table `files`) and `AndroidManifest.xml` (package `com.android.providers.media.module`). https://github.com/aosp-mirror/platform_packages_providers_mediaprovider
- **S7** Chromium, `components/history/core/browser/url_database.cc`, `visit_database.cc`, `base/time/time.h` (tables, 1601 epoch in microseconds). https://github.com/chromium/chromium/tree/main/components/history/core/browser
- **S8** Android Developers, "Support Direct Boot mode". https://developer.android.com/privacy-and-security/direct-boot
- **S9** Android Open Source Project, "File-based encryption". https://source.android.com/docs/security/features/encryption/file-based
- **S10** Android Developers, "Storage updates in Android 11". https://developer.android.com/about/versions/11/privacy/storage
- **S11** Android Open Source Project, "Scoped storage". https://source.android.com/docs/core/storage/scoped
- **S12** Android Developers, "Behavior changes: Apps targeting Android 12 — ADB backup restriction". https://developer.android.com/about/versions/12/backup-restore
- **S13** Android Developers Blog (2013), "Getting Your SMS Apps Ready for KitKat". https://android-developers.googleblog.com/2013/10/getting-your-sms-apps-ready-for-kitkat.html
- **S14** Android Developers, API reference `android.provider.Telephony`. https://developer.android.com/reference/android/provider/Telephony
- **S15** Ayers, R., Brothers, S., Jansen, W. (2014). *Guidelines on Mobile Device Forensics*, NIST SP 800-101 Rev. 1. https://doi.org/10.6028/NIST.SP.800-101r1
- **S16** SWGDE (2025). *Best Practices for Mobile Device Evidence Collection, Preservation, Handling, and Acquisition*, 18-F-003 v2.0. https://www.swgde.org/documents/published-complete-listing/18-f-003-2/
- **S17** McQuaid, J. (2018, updated). "Android Messaging Forensics – SMS/MMS and Beyond", Magnet Forensics blog. https://www.magnetforensics.com/blog/android-messaging-forensics-sms-mms-and-beyond/
- **S18** Brignoni, A. et al. ALEAPP (Android Logs Events And Protobuf Parser), artifact modules `smsmms.py`, `calllog.py`, `googleMessages.py`, `chrome.py` (path patterns). https://github.com/abrignoni/ALEAPP/tree/main/scripts/artifacts
