# Used by gui-test.ps1: a table with data, left open for the real mouse clicks.
t = newTable("Data", 2, 30)
for i in range(30):
    t.setCell(1, i + 1, i + 1)
    t.setCell(2, i + 1, (i + 1) ** 2)
