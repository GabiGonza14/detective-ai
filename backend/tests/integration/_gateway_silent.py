"""Gateway stand-in that starts but never answers `initialize` (startup-failure tests).

It ignores stdin and just sleeps, so the client times out waiting for the handshake. The sleep
is bounded so a leaked process ends by itself.
"""

import time

time.sleep(60)
