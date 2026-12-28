import os
import sys
import unittest
from pathlib import Path

import environment


def main():
    environment.set_up_server()
    environment.proxy.start()
    loader = unittest.TestLoader()
    if pattern := os.environ.get("JELLYFIN_TV_PATTERN"):
        loader.testNamePatterns = [f"*{pattern}*"]
    suite = loader.discover(str(Path(__file__).parent))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.testsRun and result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
