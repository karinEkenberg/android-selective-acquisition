"""Definitions of which artifacts can be acquired and where they live on Android.

Fill in from the artifact mapping in issue #4.
"""

# TODO (#4, #12): map artifact name -> device path or content provider, e.g.
# ARTIFACTS = {
#     "sms": "content://sms",
#     "images": "/sdcard/DCIM",
# }
ARTIFACTS: dict[str, str] = {}
