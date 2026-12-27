"""Tables by hand: control tabs (description, type and format), menus of the right button, masks of rows, filling, sorting, typing."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *

P, D = QtCore.QPoint, QtCore.QDateTime
A, B, C = [3, 1, 2, 4], [30, 10, None, 40], ["c", "a", "b", "d"]


def tests():
    old = clipboard()

    def field(t, name):
        return t.findChild(W.QWidget, name)

    def cell_pos(v, r, c):
        return v.visualRect(v.model().index(r - 1, c - 1)).center()

    def names(t):
        return [t.colName(k + 1) for k in range(t.numCols())]

    def kinds(t):
        return [str(t.column(k).columnMode()).split(".")[-1] for k in range(t.numCols())]

    def page(t, n):
        box = field(t, "tab_widget")
        box.parentWidget().show()
        box.setCurrentIndex(n)

    def choose(b, text):
        k = b.findText(text)
        if k < 0:
            raise AssertionError((text, [b.itemText(i) for i in range(b.count())]))
        b.setCurrentIndex(k)

    @case
    def description():
        t = table("Td", A, B, C)
        select(t, (1, 1))
        page(t, 0)
        look = lambda t: (names(t), [t.column(k).comment() for k in range(3)])
        was = look(t)
        field(t, "name_edit").setText("speed")
        field(t, "comment_box").setPlainText("m/s\nmean")
        field(t, "button_set_description").click()
        check("name and comment", look(t) == (["speed"] + was[0][1:], ["m/s\nmean", "", ""]), look(t))
        undone("name and comment, one step", t, look, was)
        for button_name, want in (("next_column_button", [1, 2, 0]), ("previous_column_button", [2, 1, 0])):
            got = []
            for _ in range(3):
                field(t, button_name).click()
                got.append(view(t).currentIndex().column())
            check(button_name + " goes around", got == want, got)
        check("the fields follow the column", (field(t, "name_edit").text(), field(t, "comment_box").toPlainText()) == ("speed", "m/s\nmean"), field(t, "name_edit").text())
        field(t, "next_column_button").click()
        field(t, "name_edit").setText("speed")
        drive(lambda: field(t, "button_set_description").click())
        check("two columns do not get the same name", len(set(names(t))) == 3, (names(t), boxes))

    def set_type(t, kind, format=None, digits=None):
        page(t, 1)
        choose(field(t, "type_box"), kind)
        if format:
            choose(field(t, "format_box"), format)
        if digits is not None:
            field(t, "digits_box").setValue(digits)
        field(t, "button_set_type").click()

    @case
    def numbers():
        t = table("Tn", [1234.5678, None, 2], [0.5, 1, 2])
        both = lambda t: (kinds(t), cells(t))
        was = both(t)
        select(t, (1, 1, 2, 3))
        set_type(t, "Numeric", "Scientific (e)", 2)
        check("format of the selected columns", cells(t) == [["1.23e+03", "", "2.00e+00"], ["5.00e-01", "1.00e+00", "2.00e+00"]], cells(t))
        select(t, (1, 1))
        check("the fields show the format of the column", (field(t, "format_box").currentText(), field(t, "digits_box").value()) == ("Scientific (e)", 2), field(t, "format_box").currentText())
        v = view(t)
        i = v.model().index(0, 0)
        v.model().setData(i, t.text(1, 1), QtCore.Qt.ItemDataRole.EditRole)
        check("a cell that was only opened keeps its digits", t.cell(1, 1) == 1234.5678, t.cell(1, 1))
        select(t, (1, 1, 1, 3))
        set_type(t, "Text")
        check("numbers as text: only that column", kinds(t) == ["Text", "Numeric"] and cells(t)[0][1] == "", both(t))
        text = both(t)
        call("undo")
        check("Undo of the type", kinds(t) == was[0] and t.cell(1, 1) == 1234.5678, both(t))
        call("redo")
        check("Redo of the type", both(t) == text, both(t))

    @case
    def dates():
        t = table("Te", ["26.12.2026", "", "1.2.2025", "never"], [0, 1.5, None, 31])
        both = lambda t: (kinds(t), cells(t))
        was = both(t)
        select(t, (1, 1, 1, 4))
        page(t, 1)
        choose(field(t, "type_box"), "Date and time")
        field(t, "formatLineEdit").setText("d.M.yyyy")
        field(t, "formatLineEdit").textEdited.emit("d.M.yyyy")
        check("the example of the format", "1.1.1900" in field(t, "type_info").toPlainText(), field(t, "type_info").toPlainText())
        field(t, "button_set_type").click()
        d = [t.column(0).dateTimeAt(k).date() for k in (0, 2)]
        check("texts are read with that format", d == [QtCore.QDate(2026, 12, 26), QtCore.QDate(2025, 2, 1)] and cells(t)[0] == ["26.12.2026", "", "1.2.2025", ""], both(t))
        call("undo")
        check("Undo: the texts are back", both(t) == was, both(t))
        call("redo")
        check("Redo: dates again", kinds(t)[0] == "DateTime" and cells(t)[0] == ["26.12.2026", "", "1.2.2025", ""], both(t))
        select(t, (1, 1))
        set_type(t, "Date and time", "yyyy-MM-dd")
        check("another format of dates", cells(t)[0] == ["2026-12-26", "", "2025-02-01", ""], cells(t)[0])
        check("the format has a field", field(t, "formatLineEdit").text() == "yyyy-MM-dd", field(t, "formatLineEdit").text())
        # numbers as days since a date
        select(t, (2, 1, 2, 4))
        page(t, 1)
        choose(field(t, "type_box"), "Date and time")
        choose(field(t, "format_box"), "yyyy-MM-dd hh:mm")
        b = field(t, "date_time_interval")
        units = [b.itemText(k) for k in range(b.count())]
        day = [u for u in units if "day" in u.lower()]
        choose(b, day[0])
        field(t, "date_time_0").setDateTime(D(2020, 1, 1, 0, 0, 0))
        field(t, "button_set_type").click()
        want = ["2020-01-01 00:00", "2020-01-02 12:00", "", "2020-02-01 00:00"]
        check("numbers are days since a date", cells(t)[1] == want, (cells(t)[1], units))
        c = t.column(1)
        c.setColumnMode("Numeric")
        check("and numbers again", [c.valueAt(k) for k in (0, 1, 3)] == [0, 1.5, 31], [c.valueAt(k) for k in range(4)])
        c.setColumnMode("DateTime")
        got = [c.dateTimeAt(k) for k in (0, 1, 3)]
        check("the date of zero is not forgotten", [x.toString("yyyy-MM-dd hh:mm") for x in got] == [x for x in want if x], [x.toString() for x in got])

    @case
    def months():
        t = table("Tm", ["March", "", "12"], ["Tue", "Sunday", "?"])
        select(t, (1, 1, 1, 3))
        set_type(t, "Month names", "Abbreviated month name")
        check("texts as months", cells(t)[0] == ["Mar", "", "Dec"], cells(t)[0])
        select(t, (2, 1, 2, 3))
        set_type(t, "Day names", "Number with leading zero")
        check("texts as days", kinds(t)[1] == "Day" and cells(t)[1][2] == "", cells(t)[1])
        set_type(t, "Day names", "Full day name")
        check("full names", cells(t)[1] == ["Tuesday", "Sunday", ""], cells(t)[1])

    @case
    def menus():
        t = table("Tu", A, B, C)
        was = cells(t)
        v = view(t)
        select(t, (1, 1, 1, 2))
        got = menu(lambda: right_click(v, cell_pos(v, 1, 1)), "Clear")
        check("menu of the cells", all(x in got for x in ("Plot", "Fill Selection with", "Cut", "Copy", "Paste", "Normalize Selection", "Select All", "Clear Table", "Go to Cell")), got)
        check("clear by the menu", cells(t) == [["", "", "2", "4"]] + was[1:], cells(t))
        undone("clear by the menu", t, cells, was)
        call("undo")
        select(t, (1, 1, 2, 3))
        menu(lambda: right_click(v, cell_pos(v, 1, 1)), "Fill Selection with", "Row Numbers")
        check("row numbers by the menu", cells(t) == [["1", "2", "3", "4"], ["1", "2", "3", "40"], was[2]], cells(t))
        undone("row numbers", t, cells, was)
        call("undo")
        h = v.horizontalHeader()
        right = lambda k: right_click(h, P(h.sectionViewportPosition(k) + 9, 5))
        select(t, (1, 1))
        got = menu(lambda: right(1), "Set Column(s) As", "None")
        check("menu of the columns", all(x in got for x in ("Insert Empty Columns", "Remove Columns", "Clear Columns", "Add Columns", "Sort Columns", "Change Type  Format", "Column Statistics")), got)
        pd = [str(t.column(k).plotDesignation()).split(".")[-1] for k in range(3)]
        check("the column under the mouse is selected", pd == ["X", "noDesignation", "Y"], pd)
        select(t, (2, 1, 3, 4))
        menu(lambda: right(2), "Remove Columns")
        check("both selected columns are removed", cells(t) == was[:1], cells(t))
        call("undo")
        select(t, (2, 1, 3, 4))
        menu(lambda: right(1), "Add Columns")
        check("as many columns as are selected are added", t.numCols() == 5 and len(set(names(t))) == 5, names(t))
        call("undo")
        h = v.verticalHeader()
        select(t, (1, 2, 3, 3))
        got = menu(lambda: right_click(h, P(5, h.sectionViewportPosition(1) + 5)), "Add Rows")
        check("menu of the rows", all(x in got for x in ("Insert Empty Rows", "Remove Rows", "Clear Rows", "Add Rows", "Row Statistics")), got)
        check("as many rows as are selected are added", t.numRows() == 6, t.numRows())
        call("undo")
        check("Undo", cells(t) == was, cells(t))

    @case
    def separate_rows():
        t = table("Tr", [1, 2, 3, 4, 5, 6], ["a", "b", "c", "d", "e", "f"])
        was = cells(t)
        for text, want in (("Remove Rows", ["2", "3", "5"]), ("Insert Empty Rows", ["", "1", "2", "3", "", "4", "5", "", "6"]), ("Clear Rows", ["", "2", "3", "", "5", ""])):
            select(t, (1, 1, 2, 1), (1, 4, 2, 4), (1, 6, 2, 6))
            entry(t, text)
            check(text + ": rows that are not side by side", cells(t)[0][:len(want)] == want and not any(cells(t)[0][len(want):]), cells(t))
            undone(text, t, cells, was)
            call("undo")
        select(t, (1, 2, 2, 2), (1, 5, 2, 5))
        check("copy them", (call("copySelection"), clipboard())[1].replace("\n\t\n", "\n").startswith("2\tb"), repr(clipboard()))
        t = table("Tq", [1, 2], [3, 4], [5, 6], [7, 8])
        select(t, (1, 1, 1, 2), (3, 1, 3, 2))
        entry(t, "Remove Columns")
        check("columns that are not side by side", cells(t) == [["3", "4"], ["7", "8"]], cells(t))
        call("undo")
        select(t, (1, 1, 1, 2), (4, 1, 4, 2))
        entry(t, "Insert Empty Columns")
        e = ["", ""]
        check("empty columns before columns that are not side by side", cells(t) == [e, ["1", "2"], ["3", "4"], ["5", "6"], e, ["7", "8"]], cells(t))

    @case
    def random_and_empty():
        t = M.newTable("Tz", 4, 5)
        for k, kind in enumerate(("Numeric", "Text", "DateTime", "Month")):
            t.column(k).setColumnMode(kind)
        was = cells(t)
        select(t, (1, 2, 4, 4))
        command(t, "Random Values")
        got = cells(t)
        check("random values in the selected rows of every type", all(c[0] == "" and all(c[1:4]) and not any(c[4:]) for c in got), got)
        undone("random values", t, cells, was)
        call("undo")
        t.column(2).setDateTimeAt(0, D(2026, 5, 6, 7, 8, 9))
        was = cells(t)
        select(t, (3, 1, 3, 2))
        command(t, "Row Numbers")
        check("row numbers are not written into dates", cells(t) == was, cells(t))

    def sort_dialog(order, kind=None, key=None):
        def f(d):
            for b in d.findChildren(W.QComboBox):
                for i in range(b.count()):
                    if b.itemText(i) in (order, kind, key):
                        b.setCurrentIndex(i)
            button(d, "Sort").click()
            if d.isVisible():
                d.reject()
        return f

    @case
    def sorting():
        t = table("Ts", A, B, C)
        t.column(1).setColumnMode("DateTime")
        for r, y in enumerate((2003, 2001, None, 2004)):
            if y:
                t.column(1).setDateTimeAt(r, D(y, 1, 1, 0, 0, 0))
        years = lambda t: (cells(t)[0], [x[:4] for x in cells(t)[1]], cells(t)[2])
        was = years(t)
        command(t, "Sort Table", sort_dialog("Descending", "Separately"))
        check("every column by itself", years(t) == (["4", "3", "2", "1"], ["2004", "2003", "2001", ""], ["d", "c", "b", "a"]), years(t))
        undone("sort separately", t, years, was)
        call("undo")
        command(t, "Sort Table", sort_dialog("Ascending", "Together", names(t)[1]))
        check("together, by dates", years(t) == (["1", "3", "4", "2"], ["2001", "2003", "2004", ""], ["a", "c", "d", "b"]), years(t))
        call("undo")
        command(t, "Sort Table", sort_dialog("Descending", "Together", names(t)[2]))
        check("together, by texts", years(t)[2] == ["d", "c", "b", "a"] and years(t)[0] == ["4", "3", "2", "1"], years(t))
        call("undo")
        select(t, (1, 1, 1, 4))
        entry(t, "Sort Columns", sort_dialog("Ascending", "Together"))
        check("only the selected column", years(t) == (["1", "2", "3", "4"],) + was[1:], years(t))
        call("undo")

    @case
    def pasting():
        t = table("Tp", [1, 2, 3], [4, 5, 6], ["a", "b", "c"])
        was = cells(t)
        select(t, (1, 1, 2, 3))
        clipboard("10\t20\t30\n11\t21")
        entry(t, "Paste")
        check("paste into a selection: not outside of it", cells(t) == [["10", "11", "3"], ["20", "21", "6"], ["a", "b", "c"]], cells(t))
        undone("paste into a selection", t, cells, was)
        call("undo")
        select(t, (1, 1))
        clipboard("7\t8\n9")
        entry(t, "Paste transposed")
        check("paste transposed", cells(t)[0] == ["7", "8", "3"] and cells(t)[1] == ["9", "", "6"], cells(t))
        call("undo")
        select(t, (1, 1), (2, 2))
        clipboard("7\t8\n9\t10")
        entry(t, "Paste")
        check("paste into single cells", cells(t) == [["7", "2", "3"], ["4", "10", "6"], was[2]], cells(t))
        undone("paste into single cells", t, cells, was)
        call("undo")
        select(t, (2, 1))
        clipboard("1.5\nword\n\n2")
        entry(t, "Paste")
        check("a word makes the column a text", kinds(t)[1] == "Text" and cells(t)[1] == ["1.5", "word", "", "2"], (kinds(t), cells(t)))
        call("undo")
        check("Undo: numbers again", kinds(t)[1] == "Numeric" and cells(t) == was, (kinds(t), cells(t)))

    @case
    def keyboard():
        t = table("Ty", [1, 2])
        activate(t)
        v = view(t)
        v.setCurrentIndex(v.model().index(0, 0))
        rows = []
        for _ in range(3):
            Q.keyClick(v, KEY.Key_Return)
            rows.append((v.currentIndex().row(), t.numRows()))
        check("Enter goes down and adds rows at the end", rows == [(1, 2), (2, 3), (3, 4)], rows)
        for text, want in (("2.5", ("2.5", False)), ("", ("", True))):
            v.model().setData(v.model().index(0, 0), text, QtCore.Qt.ItemDataRole.EditRole)
            check("type %r" % text, (t.text(1, 1), t.column(0).isInvalid(0)) == want, (t.text(1, 1), t.column(0).isInvalid(0)))
        tabs = field(t, "tab_widget").parentWidget()
        shown = tabs.isVisibleTo(t)
        entry(t, "Show/Hide Controls")
        check("hide the controls", tabs.isVisibleTo(t) != shown)
        entry(t, "Show/Hide Controls")
        for text, n in (("Edit Column Description", 0), ("Change Type  Format", 1), ("Assign Formula", 2)):
            tabs.hide()
            entry(t, text)
            check(text + " shows its page", tabs.isVisibleTo(t) and field(t, "tab_widget").currentIndex() == n, field(t, "tab_widget").currentIndex())

    @case
    def widths():
        t = table("Tw", [1], [2], [3])
        h = view(t).horizontalHeader()
        look = lambda: [h.sectionSize(k) for k in range(3)]
        w = h.sectionSize(0)
        select(t, (1, 1, 2, 1))
        h.resizeSection(0, w + 30)
        check("a selected column takes the others along", look() == [w + 30, w + 30, w], look())
        h.resizeSection(2, w + 50)
        check("another column is alone", look() == [w + 30, w + 30, w + 50], look())

    @case
    def dates_and_undo():
        t = M.newTable("Tx", 1, 3)
        c = t.column(0)
        c.setColumnMode("DateTime")
        d = [D(2026, 1, k, 1, 2, 3) for k in (1, 2, 3)]
        for r in (0, 2):
            c.setDateTimeAt(r, d[r])
        was = cells(t)
        c.replaceDateTimes(1, d)
        check("dates are replaced, the table is longer", [c.dateTimeAt(k) for k in range(4)] == [d[0]] + d, cells(t))
        undone("dates", t, lambda t: cells(t)[0][:3], was[0])
        call("undo")
        select(t, (1, 3))
        entry(t, "Remove Rows")
        call("undo")
        check("a removed date is back", cells(t)[0][:3] == was[0], cells(t))
        c.setInvalid(0)
        check("a cell that was made empty shows no date", cells(t)[0][0] == "", cells(t))

    @case
    def lists_of_the_formula():
        """The drop-down lists open at the field, where there is room, and do not jump to another place afterwards."""
        M.app.showNormal()
        t = M.newTable("Tl", 2, 5)
        t.showMaximized()
        page(t, 2)
        Q.qWait(100)
        for name in ("add_reference_combobox", "add_function_combobox"):
            b = field(t, name)
            b.showPopup()
            lst = b.view().window()
            seen = set()
            for _ in range(30):                                 # longer than the animation
                g = lst.geometry()
                seen.add((g.x(), g.y(), g.height()))
                Q.qWait(10)
            top, screen = b.mapToGlobal(P(0, 0)).y(), b.screen().availableGeometry()
            under = top + b.height() + g.height() <= screen.bottom()
            check(name + ": the list stays where it was opened", len(seen) == 1 and lst.isVisible(), seen)
            check(name + ": under the field when there is room, else above", abs(g.top() - top - b.height()) <= 2 if under else g.bottom() <= top + 2 or g.bottom() <= screen.bottom(), (g.top(), g.height(), top, screen.bottom()))
            b.hidePopup()
            Q.qWait(20)

    clipboard(old)


start(tests, lang="en")
