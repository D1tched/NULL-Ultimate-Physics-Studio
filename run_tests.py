import unittest,sys
from pathlib import Path
root=Path(__file__).resolve().parent
suite=unittest.defaultTestLoader.discover(str(root/'tests'))
sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
