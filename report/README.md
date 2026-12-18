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
