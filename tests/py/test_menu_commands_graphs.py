"""Every entry of the menu bar is chosen in a graph, an empty graph and a 3D plot: something has to happen.
What a command does is tested where it belongs."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from menu_case import *


def tests():
    choose_everything("Graph", "Empty graph", "3D plot")


start(tests, lang="en")
