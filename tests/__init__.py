# permette ai test di trovare il codice in src
#
# ------ en
#
# lets the tests find the code in src

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
