# Title

Karin Ekenberg, David Lindskog  
IT Security Engineer  
Enköping Vocational College  
Oscar Lindqvist  
Submission date: [Date]

## Abstract
Briefly describe the purpose, method, key findings, and conclusion.

## Table of Contents
List the headings and page numbers.

## Introduction
Provide the subject background, problem statement, purpose, research question, and any scope limitations.

## Background and Theory
In digital forensics, data acquisition is of utmost importance and is a critical step in preserving evidence. Choosing the right acquisition method requires an understanding of the evidentiary requirements and the state of the system. A full image is a bit-by-bit copy of the entire physical storage medium. It is created through static acquisition, which is performed on a powered-off system using software- or hardware-based write blockers to prevent any changes to the data (Chapter 5).

This method has both advantages and disadvantages. It preserves the entire system, including unallocated space and deleted data, which gives it high evidentiary value in legal proceedings. However, the process is time-consuming, and a great deal of irrelevant system data is also collected (Chapters 5, 10, and 11).

Selective acquisition is used in digital forensics and incident response. It allows specific files, logs, and system artifacts to be collected in a targeted manner (Chapters 5 and 6). Live acquisition can be performed on systems that have not been shut down, allowing data in RAM, active processes, and network connections to be preserved (Chapter 5). Relevant evidentiary artifacts can be extracted using tools such as KAPE, which can also be used to identify indicators of a data breach (Chapter 6). This method offers several advantages: it is fast to perform and provides immediate access to evidence for incident response (Chapters 5 and 6). However, it does not provide access to data in unallocated space or to deleted files that require more in-depth recovery (Chapters 5 and 10).

NIST SP 800-86: Forensic Framework
To ensure and maintain chain of custody and provide a forensic structure for our methodology, we apply NIST SP 800-86 to our work. The forensic framework consists of the following phases (Chapters 5 and 11):

Collection: Collect and select relevant evidence data using the chosen acquisition method and in a format that the tool can process. Verify its integrity using write protection and hashing (Chapter 5).

Examination: Extract and sort the data, and identify relevant artifacts (Chapter 6).

Analysis: Reconstruct timelines and conduct an in-depth technical analysis (Chapters 11 and 6).

Reporting: Document the process, including the methodology, tools, evidence data, and conclusions. The report should be suitable for legal or technical decision-making (Chapter 11).

## Method
We will apply the selective acquisition method described in Section 3.1, under “Background and Theory,” to evaluate how effective our tool is during testing. We will structure the work according to the phases described in NIST SP 800-86, as outlined in Section 3.2, under “Background and Theory.” The tool will be used during the collection phase to enable us to selectively preserve the artifacts chosen for the tests. These artifacts will then be examined and analyzed in accordance with the framework’s recommendations.

## Test device

The test was performed on a Samsung Galaxy A15. The device had no SIM card and had been factory reset.

<img width="1080" height="2340" alt="Screenshot_20261215_121540_Settings" src="https://github.com/user-attachments/assets/25dd6ba4-252a-4ded-ab4d-afdf783f6339" />

## Preparing the device

Developer mode was enabled on the phone to unlock the hidden menu *Developer options*. In this menu, USB debugging was enabled, which allows the computer to communicate with the phone.

Note that this step changes data on the phone. When original data must be changed, it should be done by a competent person who can also explain why it was done [1]. In this case, it was done to be able to add test data to a factory-reset phone. In a real case, where evidence is collected for court, no data should be added to the phone.

Developer mode was enabled via: Settings → About phone → Software information → Build number (tapped seven times).

<img width="1080" height="2340" alt="Screenshot_20261215_121553_Settings" src="https://github.com/user-attachments/assets/0a855446-cde2-40ca-b6da-fb95411bf853" />

USB debugging was then enabled via: Developer options → USB debugging.

<img width="1080" height="2340" alt="Screenshot_20261215_121824_Settings" src="https://github.com/user-attachments/assets/46f92a1e-496a-4729-9053-a6f191a26e0f" />

The phone was connected to the computer via USB. In the pop-up, *Transfer files* was selected.

## Tools and environment

- **Computer:** Erazer Gaming Notebook Defender P10, Windows 11
- **Android SDK Platform-Tools:** downloaded from Google's official site, developer.android.com (2026-12-15), and unzipped
- **ADB version:** 37.0.3-16887417

<img width="788" height="674" alt="Skärmbild 2026-12-15 122027" src="https://github.com/user-attachments/assets/52c951a8-4b8c-418a-8a9b-cae3332a3ffb" />

<img width="912" height="415" alt="Skärmbild 2026-12-15 121905" src="https://github.com/user-attachments/assets/0125e933-1fc3-43b4-a795-9dc2677ce50f" />

## Test data

To get a small amount of data onto the factory-reset phone, test data was generated with Claude and pushed to the project's GitHub repository. The repository was then downloaded to the computer.

A terminal was opened in the `platform-tools` folder (right-click → *Open in Terminal*).

<img width="630" height="464" alt="Skärmbild 2026-12-15 122429" src="https://github.com/user-attachments/assets/d8fd191c-feda-4e01-ae5f-216d5d51a843" />

The connection to the device was checked with `./adb devices`.

<img width="860" height="264" alt="Skärmbild 2026-12-15 122736" src="https://github.com/user-attachments/assets/cf945194-05df-40bc-a7ae-150913f16288" />

The connection did not work at first. It was solved by reconnecting the phone and restarting the ADB server with `./adb kill-server` followed by `./adb devices`.

<img width="1103" height="614" alt="Skärmbild 2026-12-15 123216" src="https://github.com/user-attachments/assets/426114ff-a636-4b3c-b23c-8df970d062cc" />

When the connection worked, the following files were pushed to the device on 2026-12-15, at approximately 12:35:

- Image with GPS data → `/sdcard/DCIM/` (5,646 bytes)
- `Budget.csv` and `meeting_notes.txt` → `/sdcard/Download/` (88 bytes in total)
- `contacts.vcf` → `/sdcard/Download/` (677 bytes)
- `sms.xml` → `/sdcard/Download/` (2,485 bytes)
- `calls.xml` → `/sdcard/Download/` (1,015 bytes)

The commands used to push the files are shown below. To reproduce, the file paths need to be changed.

<img width="1115" height="628" alt="Skärmbild 2026-12-15 123536" src="https://github.com/user-attachments/assets/67852b64-8d22-4495-9f08-25980bd386e0" />

The contacts were then imported on the phone via: Contacts → ≡ (menu) → Manage contacts → Import contacts → Internal storage → `contacts.vcf` → To: Phone → Import.

<img width="1080" height="2340" alt="Screenshot_20261215_124122_My Files" src="https://github.com/user-attachments/assets/82c03e09-5948-46eb-948f-dea1e730058b" />

<img width="1080" height="2340" alt="Screenshot_20261215_123940_Contacts" src="https://github.com/user-attachments/assets/2e35ffc6-398a-472d-bd28-0b8049230538" />

<img width="1080" height="2340" alt="Screenshot_20261215_123901_My Files" src="https://github.com/user-attachments/assets/8eb792bf-e277-4077-b4e6-dbc51fa63612" />

## Limitations and problems

Since the phone was factory reset and had no SIM card, not all sample data could be added. A Google account is required for almost everything on the phone. Therefore, only contacts, one image with GPS data and a few files were added. The rest of the data comes from browsing different websites, connecting to different Wi-Fi networks and taking pictures, including screenshots taken during the whole project. These screenshots remain on the phone and will appear in the acquisition.

`sms.xml` and `calls.xml` could not be imported on the phone and were left in the `Download` folder.

## Artifact mapping and test data

### Mapping from documentation first

Before any commands were run against the test device, the artifacts in scope (SMS/MMS, call log, images and web history) were mapped from documentation and published forensic sources. The result is in [`docs/artifact-map.md`](artifact-map.md).

The mapping was done this way for three reasons:

- **Non-intrusive.** No commands are run on a device to find the paths, so the mapping itself leaves no traces on evidence.
- **Reproducible.** Anyone can check each row by reading the cited source.
- **Usable in real cases.** An investigator can use the map on an unknown device without first exploring it.

The map was then checked on the test device with read-only commands only. The goal was to see whether the documentation matched a real, current phone, and to find vendor differences.

### Logging and identification

All commands were run in Windows PowerShell from the `platform-tools` folder. A PowerShell transcript was started before the first command and saved to an external drive, so that every command and its output is logged.

The device was identified over ADB, without root:

```powershell
./adb devices
./adb -s <serial> shell getprop ro.product.manufacturer
./adb -s <serial> shell getprop ro.product.model
./adb -s <serial> shell getprop ro.build.version.release
./adb -s <serial> shell id
```

Result:

- **Device:** Samsung Galaxy A15 (SM-A155F), Android 16
- **User:** `uid=2000(shell)`, which means no root, as expected. This matches the map.
- **Groups:** the `shell` user is a member of `sdcard_rw`, which means shared storage (for example images) can be read. This also matches the map.

At first, a second device (an emulator) was also connected, which made commands without a serial fail. From this point, every command was run with `-s <serial>` so that it could only reach the test device.

<img width="1115" height="628" alt="13" src="https://github.com/user-attachments/assets/14de7889-d042-4825-9962-83970b739805" />

### SMS and call log: access

The SMS and call log content providers were queried without root:

```powershell
./adb -s <serial> shell cmd role get-role-holders android.app.role.SMS
./adb -s <serial> shell content query --uri content://sms --projection _id
./adb -s <serial> shell content query --uri content://call_log/calls --projection _id
./adb -s <serial> shell ls /data/user_de/0/com.android.providers.telephony/databases/
./adb -s <serial> shell ls /data/data/com.android.providers.contacts/databases/
```

Results:

- Both queries returned `No result found.` This means that the data **could be accessed**, but was empty. If access had been missing, the answer would have been `Permission denial`. This matches the map: SMS and call log can be read without root.
- The default SMS app is Google Messages (`com.google.android.apps.messaging`). According to the map, SMS still ends up in the system SMS database. RCS chats most likely end up only in Google Messages' own database, which requires root.
- The SMS database folder returned `Permission denied`. The folder exists but is locked. This matches the map (requires root).
- The call log folder returned `No such file or directory`, a different answer than for SMS.

<img width="1115" height="628" alt="14" src="https://github.com/user-attachments/assets/890ec708-1975-4539-80a3-289a8a0aefc0" />

To find out why, the installed packages were listed:

```powershell
./adb -s <serial> shell pm list packages | findstr contacts
```

The package `com.samsung.android.providers.contacts` exists on the device. Samsung uses its own package name for the call log provider, so the standard path in the map does not match this device. This was added to the map as a vendor difference.

<img width="1115" height="628" alt="15" src="https://github.com/user-attachments/assets/89507070-9348-4694-9a87-5e2f90257085" />

### Images and files

The shared storage was listed, and the test files were hashed on the device:

```powershell
./adb -s <serial> shell ls -la /sdcard/DCIM/
./adb -s <serial> shell ls -la /sdcard/DCIM/Camera/
./adb -s <serial> shell ls -la /sdcard/Download/
./adb -s <serial> shell sha256sum <test image> /sdcard/Download/Budget.csv /sdcard/Download/meeting_notes.txt
./adb -s <serial> shell content query --uri content://media/external/images/media
./adb -s <serial> shell ls /sdcard/Android/data/
```

<img width="1115" height="628" alt="16" src="https://github.com/user-attachments/assets/65361427-e2e0-4e5a-85b6-628f5657cf0c" /> The contents of `DCIM`, `DCIM/Camera` and `Download`, listed with `ls -la` over ADB without root. The test image is in `DCIM` with a size of 5,646 bytes.

<img width="1115" height="628" alt="17" src="https://github.com/user-attachments/assets/566e84f8-4f48-46c2-957e-3d892d0a61ad" /> SHA-256 for the test image and two test files, calculated on the device. All three values are identical to `ground_truth.json`.

<img width="1115" height="628" alt="18" src="https://github.com/user-attachments/assets/14fb4f2d-3f8f-4d9d-85f0-ad2063022f59" /> The device's image index (MediaStore), read over ADB without root. 12 images are listed, among them the test image (row 6) and two camera images.

<img width="1115" height="704" alt="19" src="https://github.com/user-attachments/assets/ab5b68e1-3bfd-44de-88c9-23874bf6822a" /> The folder `Android/data` can be listed over ADB without root on the Samsung A15 with Android 16.

What this shows compared to the map:

- Images and files can be reached without root. This matches the map.
- The hash values match exactly. The files have not changed since they were added.
- Screenshots are stored in `DCIM/Screenshots`, not in `Pictures/`. This is a Samsung difference.
- `Android/data` could be read. The map says not to count on this, so this is a new vendor difference.

**Note on timestamps.** The test image has three different times, depending on where it is read:

| Source | Time |
|---|---|
| File name / EXIF | 12 Dec 15:30 |
| File system (modified) | 15 Dec 09:56 |
| MediaStore `date_added` | 15 Dec 12:34 |

This matters for the timeline analysis, since the time depends on where it is read.

`sms.xml`, `calls.xml` and `contacts.vcf` were still in `Download`, but SMS and calls had not been imported yet. This explains the empty results above.

### Test data, round 2: calls and SMS

The first round of test data (2026-12-15) added files, one image with GPS data and contacts. SMS and calls could not be imported without a Google account. An attempt with the app *SMS Backup & Restore* also failed.

In the second round (2026-12-18), calls and SMS were written directly to the content providers over ADB. **This is preparation of the test device and changes data on the phone. It must never be done on a device that holds evidence.**

**Calls.** Six test calls were inserted with `content insert`, one command per call:

```powershell
./adb -s <serial> shell content insert --uri content://call_log/calls --bind number:s:<number> --bind type:i:<type> --bind date:l:<epoch ms> --bind duration:i:<seconds>
```

<img width="1115" height="704" alt="20" src="https://github.com/user-attachments/assets/7fd12d5c-5c04-4e8e-a412-14618a15299e" /> Six test calls inserted into the call log with `content insert` over ADB.

<img width="1115" height="704" alt="21" src="https://github.com/user-attachments/assets/8ddaaeb8-5336-4adf-8160-06eb37347a23" /> The call log checked over ADB without root. Six rows with number, type and time, all matching `calls.xml` and `ground_truth.json`.

**SMS.** The same approach did not work for SMS:

<img width="1115" height="704" alt="22" src="https://github.com/user-attachments/assets/9301edb0-f36e-4687-9362-83c68d9e2209" /> Attempt to insert an SMS over ADB. Android silently rejected it (`No result found.`), since only the default SMS app may write SMS.

The SMS protection (AppOps `WRITE_SMS`) was temporarily lifted for the `shell` user, the SMS were inserted, and the protection was then restored:

```powershell
./adb -s <serial> shell appops set com.android.shell WRITE_SMS allow
./adb -s <serial> shell content insert --uri content://sms --bind address:s:<number> --bind body:s:"<text>" --bind type:i:<1 or 2> --bind date:l:<epoch ms>
./adb -s <serial> shell appops set com.android.shell WRITE_SMS default
```

<img width="1115" height="704" alt="23" src="https://github.com/user-attachments/assets/44aa7fe0-e653-4ae0-87b1-7795580f23d7" /> The SMS protection (AppOps `WRITE_SMS`) temporarily lifted for ADB, and 7 test SMS inserted.

Seven of eight SMS were inserted. The eighth contains Swedish characters (å, ä, ö), which were not passed correctly through PowerShell and ADB, so it was left out.

After this, the contacts were imported (see *Test data* above) and a number of websites were visited in Chrome. These are different from the ones listed in `ground_truth.json`.

### Timeline, 2026-12-18

| Time | What |
|---|---|
| 09:37 | Logging started (PowerShell transcript) |
| 09:38–09:40 | Identification: model, Android version, no root |
| 09:43–09:45 | SMS and call log: access tested (empty), Samsung package found |
| 09:50 | Images and files: listing, SHA-256, MediaStore, `Android/data` |
| 10:05–10:10 | *SMS Backup & Restore* tested, failed |
| 10:12–10:15 | Connection lost and restored |
| 10:16 | 6 calls inserted over ADB (preparation) |
| 10:18 | SMS over ADB rejected by AppOps |
| 10:20–10:22 | Protection temporarily lifted, 7 SMS inserted (preparation) |
| ~10:25 | Protection restored, contacts imported, Chrome visits made |
| **10:26** | **Starting point for the test data** |

Earlier events on the device:

- 15 Dec 09:56: test files added to the device
- 16 Dec 17:13: the two camera images taken

### Test data at the starting point

At 2026-12-18 10:26 the test device (Samsung SM-A155F, Android 16) contains:

- 6 calls
- 7 SMS
- 5 contacts
- 3 test files, plus the import files left in `Download`
- 2 camera images
- Screenshots
- Chrome visits

Everything that is added to the device after this time is not part of the test data.

### App-private data (root only)

Finally, the app-private folders for the browsers and Google Messages were checked:

- Chrome, Samsung Internet and Google Messages all returned `Permission denied`. They require root. This matches the map.
- The readable part of Chrome's folder only contains `files/`, no history. This matches the map.
- The image index exists in three packages on Samsung: Google's, the old Android one and Samsung's own. Which of them holds the database cannot be seen without root. This does not matter for the tool, since it reads through `content://media`.

<img width="1115" height="704" alt="24" src="https://github.com/user-attachments/assets/5cdc9b36-0a76-4b27-ae98-9d1c5fde24a4" />

### Result of the verification

| Result | Count | What |
|---|---|---|
| Matched the map | 11 | |
| Differed | 2 | Samsung's package name for the call log, and the screenshot folder (`DCIM/Screenshots`) |
| Uncertain | 2 | Which package holds the image index database, and that `Android/data` could be read |

**Main lesson for the tool:** use the `content://` URIs, not file paths. They worked even though Samsung uses different package names.


## References

[1] Association of Chief Police Officers, *ACPO Good Practice Guide for Digital Evidence*, ver. 5, 2012.


## Results
Present the findings without interpretation.

## Analysis and Discussion
Explain what the results mean, how they relate to the research question, and whether the work has any limitations.

## Conclusion
Briefly answer the research question and suggest possible areas for further research.

## References
Use IEEE style. Number citations consecutively in the text and list the corresponding sources here.

## Appendices
Include appendices here.
