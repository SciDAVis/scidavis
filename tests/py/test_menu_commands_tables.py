"""Every entry of the menu bar is chosen in a table, a matrix and a note: something has to happen.
What a command does is tested where it belongs."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from menu_case import *


def tests():
    choose_everything("Table", "Matrix", "Note")


start(tests, lang="en")
