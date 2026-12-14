# Test data

Fictional data to load onto the test phone. **No real personal data.**
Phone numbers are in the range PTS reserves for fiction (070-1740605..699).

`ground_truth.json` lists exactly what is loaded. After an acquisition, compare the
output with it: everything should be there, with the same SHA-256 for files.

| File | What | Count |
|---|---|---|
| `contacts.vcf` | Contacts | 5 |
| `sms.xml` | SMS (for the app *SMS Backup & Restore*) | 8 |
| `calls.xml` | Call log (same app) | 6 |
| `files/DCIM/` | Photo with EXIF and GPS | 1 |
| `files/Download/` | Text file and CSV | 2 |

## Load it onto the phone

Works without a SIM card. Run from the repo folder.

1. **Connect.** Turn on USB debugging, plug in, then run `adb devices`.
2. **Files:**
   ```bash
   adb push tests/testdata/files/DCIM/. /sdcard/DCIM/
   adb push tests/testdata/files/Download/. /sdcard/Download/
   ```
3. **Copy the import files over:**
   ```bash
   adb shell mkdir -p /sdcard/TestImport
   adb push tests/testdata/contacts.vcf tests/testdata/sms.xml tests/testdata/calls.xml /sdcard/TestImport/
   ```
4. **Contacts:** Contacts app → Settings → Import → choose `contacts.vcf`.
5. **SMS and calls:** Install *SMS Backup & Restore* from Play Store → Restore →
   pick `sms.xml` and `calls.xml` in `TestImport`. Allow it to be the default SMS app
   for a moment, then switch back afterwards.
6. **Browser:** Open Chrome and visit the 3 links in `browser_visits_manual` in `ground_truth.json`.
7. **Clean up:** `adb shell rm -r /sdcard/TestImport`
8. **Write down** the date, time and phone model in `docs/notes/`. That is the starting point for the tests.

## Change the data

Edit the lists in `generate.py` and run `python tests/testdata/generate.py`
(needs `pip install pillow`). This rewrites all files and `ground_truth.json`.
