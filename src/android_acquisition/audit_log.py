"""Audit log for the chain of custody.

Fields are decided by the logging requirements in issue #7
(e.g. timestamp in UTC, examiner, command, result).
"""

# TODO (#11): append-only log, one entry per step.
