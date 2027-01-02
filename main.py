# ==================================================
# RAB - programming lang
# ==================================================
#
# @author: pierfy-dev
# @project: RAB
# @version: 0.6.0-beta.1
# @description: RAB programming language interpreter
# @status: In development
# @license: MIT
#
# @repository: https://github.com/pierfy-dev
# @created: 31/12/2026
# @last_update: 02/01/2027 [00:26 UTC]
#
# ==================================================

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from rabc.driver import main


if __name__ == "__main__":
    main()