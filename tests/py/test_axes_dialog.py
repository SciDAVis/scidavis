"""The dialog of the axes as a person uses it: kinds of labels, limits and steps of dates and times, fonts, colours, wrong
input. What was set is read from the numbers drawn at the axis and from the project."""
import os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *
from PyQt6 import QtGui

Q = QtTest.QTest
D = QtCore.QDateTime
BOTTOM, LEFT, TOP, RIGHT = range(4)


def tests():
    t = table("A", [1, 2, 3, 4, 5], [2, 4, 6, 8, 10], ["one", "two", "three", "four", "five"])
    same = lambda a, b: abs(a - b) <= 1e-9 * max(1, abs(b))

    def graph(of=t, col="2"):
        w = M.plot(of, col, 0)
        w.show(); activate(w); Q.qWait(20)
        return w

    def saved(w):
        """The lines of the graph in the project: {word: [values]}; "scale" has a list for each axis of Qwt."""
        f = tmpfile("axes_dialog.sciprj")
        M.rootFolder().save(f)
        block = [b for b in open(f, encoding="utf-8").read().split("<multiLayer>")[1:] if b.lstrip().startswith(w.name() + "\t")][0].split("</multiLayer>")[0]
        out = {"scale": {}, "text": block}
        for l in block.splitlines():
            p = l.rstrip("\t").split("\t")
            if p[0] == "scale":
                out["scale"][int(p[1])] = [float(x) for x in p[2:]]
            else:
                out[p[0]] = p[1:]
        return out

    def drawn(w):
        """All texts of the picture."""
        f = tmpfile("axes_dialog.svg")
        w.activeLayer().replot()
        w.export(f)
        return re.findall(r">([^<>\n]+)</text>", open(f, encoding="utf-8").read())

    class Dialog:
        def __init__(self, d):
            self.d = d
            self.tabs = d.findChildren(W.QTabWidget)[0]
            page = lambda name: [self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.tabText(i) == name][0]
            self.pages = {n: page(n) for n in ("Scale", "Axis", "General")}
            s = self.pages["Scale"]
            self.start, self.end = sorted([e for e in s.findChildren(W.QLineEdit) if e.parentWidget() is s.findChildren(W.QCheckBox)[0].parentWidget()], key=lambda e: e.y())
            self.step = [e for e in s.findChildren(W.QLineEdit) if e not in (self.start, self.end) and not isinstance(e.parentWidget(), (W.QAbstractSpinBox, W.QComboBox))][0]
            self.unit = self.step.parentWidget().findChildren(W.QComboBox)[0]
            a = self.pages["Axis"]
            self.type = combo(a, "Day of the week")
            self.labels = [g for g in a.findChildren(W.QGroupBox) if g.title() == "Show Labels"][0]
            f = dict((n.split("'")[1], x) for n, x in fields(self.labels) if "'" in n)
            boxes_ = sorted((c for c in self.labels.findChildren(W.QComboBox)), key=lambda c: self.labels.layout().getItemPosition(self.labels.layout().indexOf(c))[0])
            self.column, self.table, self.format = boxes_
            self.precision, self.angle = sorted(self.labels.findChildren(W.QSpinBox), key=lambda c: self.labels.layout().getItemPosition(self.labels.layout().indexOf(c))[0])

        def show(self, page, axis):
            self.tabs.setCurrentWidget(self.pages[page])
            self.pages[page].findChildren(W.QListWidget)[0].setCurrentRow(axis)
            Q.qWait(5)
            return self

        def kind(self, name):
            self.choose(self.type, name)

        def choose(self, c, name):
            i = c.findText(name)
            assert i >= 0, (name, [c.itemText(k) for k in range(c.count())])
            c.setCurrentIndex(i)
            c.activated.emit(i)

        def apply(self):
            button(self.d, "Apply").click()
            Q.qWait(5)

    def dialog(w, work):
        activate(w)
        messages.clear()
        got = with_dialog(lambda: call("showAxisDialog"), lambda d: work(Dialog(d)))
        Q.qWait(10)
        return got

    def axis(w, which, name, *more, on=None):
        """The kind of an axis is chosen, `more` are the functions called before Apply."""
        def work(d):
            d.show("Axis", which)
            d.kind(name)
            for m in more:
                m(d)
            d.apply()
        dialog(w, work)

    has = lambda texts, *want: [x for x in want if x not in texts]

    @case
    def names():
        w = graph()
        w.activeLayer().setScale(2, 1, 5, 1.0)
        axis(w, BOTTOM, "Text from table", lambda d: d.choose(d.column, "A_3"))
        check("texts of a column at the axis", not has(drawn(w), "one", "three", "five") and saved(w)["AxisType"][2] == "1;A_3", (drawn(w), messages))
        check("the dialog shows the column", dialog(w, lambda d: (d.show("Axis", BOTTOM), d.type.currentText(), d.column.currentText())[1:]) == ("Text from table", "A_3"))
        for short, first, long, name in (("Mon", "M", "Monday", "Day of the week"), ("Jan", "J", "January", "Month")):
            for i, want in enumerate((short, long, first)):
                axis(w, BOTTOM, name, lambda d: d.format.setCurrentIndex(i), lambda d: d.format.activated.emit(i))
                check("%s: %s" % (name, want), want in drawn(w), (drawn(w), messages))
                seen = dialog(w, lambda d: (d.show("Axis", BOTTOM), d.type.currentText(), d.format.currentIndex())[1:])
                check("%s: %s is shown again" % (name, want), seen == (name, i), seen)
        axis(w, BOTTOM, "Column Headings", lambda d: d.choose(d.table, "A"))
        check("names of columns", not has(drawn(w), "2") and saved(w)["AxisType"][2].endswith(";A"), (saved(w)["AxisType"], messages))
        check("the dialog shows the table", dialog(w, lambda d: (d.show("Axis", BOTTOM), d.type.currentText(), d.table.currentText())[1:]) == ("Column Headings", "A"))
        axis(w, BOTTOM, "Numeric")
        check("numbers again", not has(drawn(w), "1", "3", "5") and saved(w)["AxisType"][2] == "0", drawn(w))

    @case
    def switched():
        """The labels, or the whole axis, are switched off and on: they are what they were."""
        w = graph()
        l = w.activeLayer()
        l.setScale(2, 1, 5, 1.0)
        for name, more, word in (("Text from table", lambda d: d.choose(d.column, "A_3"), "three"), ("Column Headings", lambda d: d.choose(d.table, "A"), None),
                                 ("Time", lambda d: d.format.setEditText("hh:mm:ss.zzz"), "00:00:00.003"), ("Date", lambda d: d.format.setEditText("yyyy-MM-dd"), "1900-01-04"),
                                 ("Month", lambda d: d.choose(d.format, d.format.itemText(1)), "March")):
            axis(w, BOTTOM, name, more)
            before = saved(w)["AxisType"][2]
            check(name + ": drawn", word is None or word in drawn(w), (drawn(w), before, messages))

            def labels(d):
                d.show("Axis", BOTTOM)
                Q.mouseClick(d.labels, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(12, 8))
                if d.labels.isChecked():
                    return "not switched off"
                d.apply()
                off = saved(w)["EnabledTickLabels"][2]
                Q.mouseClick(d.labels, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(12, 8))
                d.apply()
                return off
            off = dialog(w, labels)
            check(name + ": labels off and on", off == "0" and saved(w)["EnabledTickLabels"][2] == "1" and saved(w)["AxisType"][2] == before and (word is None or word in drawn(w)) and not messages, (off, before, saved(w)["AxisType"], messages))

            def whole(d):
                d.show("Axis", BOTTOM)
                b = [x for x in d.pages["Axis"].findChildren(W.QCheckBox) if x.text() == "Show"][0]
                b.click()
                off = saved(w)["EnabledAxes"][2]
                b.click()
                return off
            off = dialog(w, whole)
            check(name + ": the axis off and on", off == "0" and saved(w)["EnabledAxes"][2] == "1" and saved(w)["AxisType"][2] == before and (word is None or word in drawn(w)) and not messages, (off, before, saved(w)["AxisType"], messages))

    @case
    def dates():
        """A column of dates and times: the limits are written as dates, steps have units."""
        c = M.newTable("Dt", 2, 5)
        x = c.column(0)
        x.setColumnMode("DateTime")
        for i in range(5):
            x.setDateTimeAt(i, D(QtCore.QDate(2024, 1, 1 + i), QtCore.QTime(0, 0)))
            c.setCell(2, i + 1, i)
        w = graph(c)
        day = lambda n, h=0: D(QtCore.QDate(2024, 1, n), QtCore.QTime(h, 0)).toMSecsSinceEpoch() / 86400000 + 2440587.5
        check("the axis has dates", saved(w)["AxisType"][2].startswith("22;"), saved(w)["AxisType"])

        def limits(d):
            d.show("Scale", BOTTOM)
            seen = d.start.text(), d.end.text(), [d.unit.itemText(i) for i in range(d.unit.count())], d.unit.currentText()
            d.start.setText("2024-01-02 00:00:00"); d.end.setText("2024-01-04 12:00:00")
            [b for b in d.pages["Scale"].findChildren(W.QRadioButton) if b.text() == "Step"][0].click()
            d.step.setText("1"); d.choose(d.unit, "days")
            d.apply()
            return seen
        seen = dialog(w, limits)
        check("limits are shown as dates", re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", seen[0]) and seen[2] == ["millisec.", "sec.", "min.", "hours", "days", "weeks"], seen)
        s = saved(w)["scale"][2]
        check("limits as dates", same(s[0], day(2)) and same(s[1], day(4, 12)) and same(s[2], 1), (s, messages))
        for unit, number, size, shown in (("hours", 6, 6 / 24, ("6", "hours")), ("min.", 90, 90 / 1440, ("90", "min.")), ("sec.", 100, 100 / 86400, ("100", "sec.")), ("sec.", 86401, 86401 / 86400, ("86401", "sec.")),
                                          ("days", 1, 1, ("24", "hours")), ("weeks", 1, 7, ("168", "hours")), ("millisec.", 43200000, .5, ("12", "hours"))):
            def work(d):
                d.show("Scale", BOTTOM)
                d.step.setText(str(number)); d.choose(d.unit, unit)
                d.apply()
            dialog(w, work)
            got = saved(w)["scale"][2]
            check("a step of %d %s" % (number, unit), abs(got[2] - size) < 1e-9 and same(got[0], day(2)) and same(got[1], day(4, 12)), (got, messages))

            def again(d):
                d.show("Scale", BOTTOM)
                seen = d.step.text(), d.unit.currentText()
                d.apply()
                return seen
            seen = dialog(w, again)
            now = saved(w)["scale"][2]
            check("a step of %d %s: the dialog that changes nothing" % (number, unit), abs(now[2] - size) < 1e-12 and seen == shown, (seen, now))
        for text in ("2024-02-30 00:00:00", "yesterday", ""):
            def wrong(d):
                d.show("Scale", BOTTOM)
                d.start.setText(text)
                d.apply()
            before = saved(w)["scale"][2]
            dialog(w, wrong)
            check("a date that does not exist: %r" % text, len(messages) == 1 and saved(w)["scale"][2] == before, (messages, saved(w)["scale"][2]))

        def short(d):
            d.show("Scale", BOTTOM)
            d.start.setText("2024-01-01")
            d.apply()
        dialog(w, short)
        check("a date without a time is midnight", same(saved(w)["scale"][2][0], day(1)) and not messages, (saved(w)["scale"][2], messages))
        axis(w, BOTTOM, "Date & Time", lambda d: d.format.setEditText("dd/MM hh"))
        w.activeLayer().setScale(2, day(1), day(5), 1.0)
        check("a format of dates by hand", all(any(re.fullmatch(d + r" \d\d", x) for x in drawn(w)) for d in ("01/01", "03/01")), (drawn(w), messages))

        for name, format, want in (("Date", "yyyy-MM-dd", r"2024-01-0\d"), ("Time", "hh:mm", r"\d\d:00")):
            axis(w, BOTTOM, name, lambda d: d.format.setEditText(format))
            check("%s for a column of dates and times: only the format is another" % name, any(re.fullmatch(want, x) for x in drawn(w)) and not messages, (drawn(w), saved(w)["AxisType"], messages))

    @case
    def pages():
        """The kind of the axis is changed on its page, then the limits are looked at: they are dates, or numbers again."""
        w = graph()
        w.activeLayer().setScale(2, 0, 30)

        def work(d):
            d.show("Axis", BOTTOM); d.kind("Date"); d.format.setEditText("yyyy-MM-dd"); d.apply()
            d.tabs.setCurrentWidget(d.pages["Scale"])
            a = d.start.text(), d.unit.count()
            d.show("Axis", BOTTOM); d.kind("Numeric"); d.apply()
            d.tabs.setCurrentWidget(d.pages["Scale"])
            return a + (d.start.text(), d.end.text(), d.unit.count())
        got = dialog(w, work)
        check("limits after another kind of the axis", got == ("1900-01-01", 2, "0", "30", 0), (got, messages))

    @case
    def kept():
        """The dialog is opened on the page of the scale and applied: the limits are what they were, to the last digit."""
        w = graph()
        l = w.activeLayer()
        for a, b, step in ((123456.789, 123457.125, 0), (0.1234567891, 0.2, 0), (1e-9, 3.00000001e-9, 0), (1, 100, 0.333333333333), (-5, 1234567, 100001)):
            l.setScale(2, a, b, step)
            before = saved(w)["scale"][2]
            dialog(w, lambda d: (d.show("Scale", BOTTOM), d.apply()))
            check("limits %g, %g are kept" % (a, b), saved(w)["scale"][2] == before, (before, saved(w)["scale"][2]))
        for name, more, a, b in (("Time", "hh:mm:ss.zzz", 0, 5000), ("Time", "h:mm", 3600000, 86400000 * 2), ("Date", "yyyy-MM-dd", 0, 10), ("Date", "yyyy-MM-dd", 0.5, 100.25)):
            l.setScale(2, a, b)
            axis(w, BOTTOM, name, lambda d: d.format.setEditText(more))
            before = saved(w)["scale"][2]
            seen = dialog(w, lambda d: (d.show("Scale", BOTTOM), (d.start.text(), d.end.text()), d.apply())[1])
            check("%s: limits %g, %g are kept" % (name, a, b), saved(w)["scale"][2] == before, (seen, before, saved(w)["scale"][2], messages))

    @case
    def times():
        w = graph()
        l = w.activeLayer()
        l.setScale(2, 0, 10000)
        axis(w, BOTTOM, "Time", lambda d: d.format.setEditText("hh:mm:ss"))

        def work(d):
            d.show("Scale", BOTTOM)
            units = [d.unit.itemText(i) for i in range(d.unit.count())]
            d.start.setText("01:00:00"); d.end.setText("03:30:00")
            [b for b in d.pages["Scale"].findChildren(W.QRadioButton) if b.text() == "Step"][0].click()
            d.step.setText("30"); d.choose(d.unit, "min.")
            d.apply()
            return units
        units = dialog(w, work)
        s = saved(w)["scale"][2]
        check("limits and the step of times", units == ["millisec.", "sec.", "min.", "hours"] and s[:3] == [3600000, 12600000, 1800000], (units, s, messages))
        check("times at the axis", not has(drawn(w), "01:00:00", "02:30:00", "03:30:00"), drawn(w))
        for unit, k in (("millisec.", 1), ("sec.", 1000), ("hours", 3600000)):
            dialog(w, lambda d: (d.show("Scale", BOTTOM), d.step.setText("1800000" if k == 1 else "1800" if k == 1000 else "0.5"), d.choose(d.unit, unit), d.apply()))
            check("a step of time in " + unit, saved(w)["scale"][2][2] == 1800000, saved(w)["scale"][2])
        axis(w, BOTTOM, "Numeric")
        l.setScale(2, 0, 30)
        axis(w, BOTTOM, "Date", lambda d: d.format.setEditText("yyyy-MM-dd"))

        def date(d):
            d.show("Scale", BOTTOM)
            units = [d.unit.itemText(i) for i in range(d.unit.count())]
            seen = d.start.text()
            d.start.setText("1900-01-08"); d.end.setText("1900-02-05")
            [b for b in d.pages["Scale"].findChildren(W.QRadioButton) if b.text() == "Step"][0].click()
            d.step.setText("1"); d.choose(d.unit, "weeks")
            d.apply()
            return units, seen
        got = dialog(w, date)
        s = saved(w)["scale"][2]
        check("limits and the step of days", got[0] == ["days", "weeks"] and got[1].startswith("1900-01-01") and s[:3] == [7, 35, 7], (got, s, messages))
        check("dates at the axis", not has(drawn(w), "1900-01-08", "1900-01-15", "1900-02-05"), drawn(w))

    @case
    def wrong():
        w = graph()
        w.activeLayer().setScale(2, 0, 10, 2.0)
        before = saved(w)["scale"][2]
        for what, field, text in (("start", "start", "1+"), ("end", "end", "abc"), ("step", "step", "2*"), ("step", "step", "0"), ("step", "step", ""), ("start", "start", "1/0"), ("start", "start", "10")):
            dialog(w, lambda d: (d.show("Scale", BOTTOM), getattr(d, field).setText(text), d.apply()))
            check("wrong %s %r: a message, nothing is changed" % (what, text), len(messages) == 1 and saved(w)["scale"][2] == before, (messages, saved(w)["scale"][2]))
        dialog(w, lambda d: (d.show("Scale", BOTTOM), d.start.setText("2*pi"), d.end.setText("10^2"), d.apply()))
        check("limits as formulas", saved(w)["scale"][2][:2] == [6.28318530717959, 100], (saved(w)["scale"][2], messages))

        def formula(d):
            d.show("Axis", BOTTOM)
            box(d.labels, "Formula").click()
            [e for e in d.labels.findChildren(W.QTextEdit)][0].setPlainText("2*(")
            d.apply()
        dialog(w, formula)
        check("a wrong formula of the numbers: a message", len(messages) == 1 and "<AxisFormula" not in saved(w)["text"], (messages, saved(w)["text"][-400:]))

    @case
    def look():
        """Fonts, colours, ticks, titles of each of the four axes."""
        w = graph()
        l = w.activeLayer()
        for a in (1, 3):
            l.enableAxis(a)
        for which, qwt, name in ((BOTTOM, 2, "bottom"), (LEFT, 0, "left"), (TOP, 3, "top"), (RIGHT, 1, "right")):
            def font(size):
                def work(f):
                    [s for s in f.findChildren(W.QLineEdit)][2].setText(str(size))
                    x = f.currentFont(); x.setPointSize(size); f.setCurrentFont(x)
                    f.accept()
                return work

            def colour(c):
                def work(f):
                    f.setCurrentColor(QtGui.QColor(c)); f.accept()
                return work

            def work(d):
                d.show("Axis", which)
                a = d.pages["Axis"]
                if not d.labels.isChecked():
                    Q.mouseClick(d.labels, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(12, 8))
                drive(button(a, "Axis Font").click, font(17 + which))
                drive(button(a, "Font").click, font(27 + which))
                of = lambda group: [b for b in a.findChildren(W.QWidget) if b.metaObject().className() == "ColorButton" and (b.parentWidget() is d.labels) == group][0]
                for group, c in ((False, "#ff0000"), (True, "#0000ff")):
                    b = of(group)
                    drive((b if hasattr(b, "click") else b.findChildren(W.QAbstractButton)[0]).click, colour(c))
                title = [e for e in a.findChildren(W.QTextEdit) if e.parentWidget() is not d.labels][0]
                title.setPlainText("title " + name)
                major, minor = [c for c in a.findChildren(W.QComboBox) if c.findText("In & Out") >= 0]
                d.choose(major, "In"); d.choose(minor, "None")
                stand = [s for s in a.findChildren(W.QSpinBox) if s.maximum() == 1000][0]
                stand.setValue(3 + which)
                if which in (BOTTOM, TOP):
                    d.angle.setValue(45)
                d.apply()
            dialog(w, work)
            s = saved(w)
            check(name + ": fonts", l.axisFont(qwt).pointSize() == 17 + which and l.axisTitleFont(qwt).pointSize() == 27 + which, (l.axisFont(qwt).pointSize(), l.axisTitleFont(qwt).pointSize()))
            check(name + ": colours", s["AxesColors"][qwt] == "#ffff0000" and s["AxesNumberColors"][qwt] == "#ff0000ff", (s["AxesColors"], s["AxesNumberColors"]))
            check(name + ": title, ticks, stand-off", s["AxesTitles"][which] == "title " + name and s["MajorTicks"][qwt] == "3" and s["MinorTicks"][qwt] == "0" and s["AxesBaseline"][qwt] == str(3 + which), (s["AxesTitles"], s["MajorTicks"], s["MinorTicks"], s["AxesBaseline"]))
            check(name + ": the angle", s["LabelsRotation"] == ["45", "45" if which in (TOP, RIGHT) else "0"], s["LabelsRotation"])

    @case
    def by_mouse():
        """A double click on an axis opens the page of the scale for this axis."""
        w = graph()
        for a in (1, 3):
            w.activeLayer().enableAxis(a)
        Q.qWait(20)
        plot = w.activeLayer().canvas().parentWidget()
        scales = [s for s in plot.findChildren(W.QWidget) if s.metaObject().className() == "QwtScaleWidget"]
        c = w.activeLayer().canvas().geometry().center()
        for s in scales:
            g = s.geometry()
            want = TOP if g.bottom() < c.y() and g.width() > g.height() else BOTTOM if g.top() > c.y() else LEFT if g.right() < c.x() else RIGHT
            on_ticks = {TOP: QtCore.QPoint(g.width() // 2, g.height() - 4), BOTTOM: QtCore.QPoint(g.width() // 2, 4), LEFT: QtCore.QPoint(g.width() - 4, g.height() // 2), RIGHT: QtCore.QPoint(4, g.height() // 2)}[want]
            got = with_dialog(lambda: Q.mouseDClick(s, QtCore.Qt.MouseButton.LeftButton, pos=on_ticks), lambda d: (d.findChildren(W.QTabWidget)[0].tabText(d.findChildren(W.QTabWidget)[0].currentIndex()), d.findChildren(W.QTabWidget)[0].currentWidget().findChildren(W.QListWidget)[0].currentRow()))
            check("a double click on the axis %d" % want, got == ("Scale", want), got)


start(tests, lang="en")
