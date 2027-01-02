"""
DISABLED SAFETY SHIM.

The previous implementation generated The Calm Life nature clips and uploaded
them to YouTube, despite this repository being for Don't Get Left Behind.
It also allowed public uploads and automatically replenished its queue.

Do not re-enable this file until a DGLB-specific production and review process
has been implemented. This repository's current GitHub Actions workflow only
packages review-ready content; it does not upload or publish videos.
"""


def main():
    raise RuntimeError(
        "YouTube publishing is disabled. The previous publisher was "
        "misrouted to The Calm Life and could publish publicly. "
        "Prepare and review DGLB content first; no upload was attempted."
    )


if __name__ == "__main__":
    main()
