/***************************************************************************
    File                 : CodeEdit.cpp
    Project              : SciDAVis
    Description          : The code editor of notes / scripts (QScintilla)
 ***************************************************************************/
#include "CodeEdit.h"
#include "Notebook.h"
#include "ScriptEdit.h" // keeps the font of both kinds of editors
#include "Note.h"

#include <QHash>
#include <QPointer>
#include <Qsci/qscilexerpython.h>
#include <Qsci/qsciprinter.h>

#include <QAction>
#include <QApplication>
#include <QContextMenuEvent>
#include <QFileDialog>
#include <QFileInfo>
#include "SavedFont.h"
#include <QMenu>
#include <QMessageBox>
#include "PrinterChoice.h"
#include <QRegularExpression>
#include <QStringConverter>
#include <QTextStream>

namespace {
bool s_lineNumbers = true;
bool s_whitespace = false;
bool s_wrap = false;

QRegularExpression cellMarkerRe()
{
    return QRegularExpression(QStringLiteral(R"(^\s*#\s*%%)"));
}
} // namespace

// ---- shared look ---------------------------------------------------------------------------------
QFont CodeEdit::editorFont()
{
    return ScriptEdit::editorFont();
}

void CodeEdit::setEditorFont(const QFont &f)
{
    ScriptEdit::setEditorFont(f); // the formula fields, and the common store
    for (QWidget *w : QApplication::allWidgets())
        if (auto *e = qobject_cast<CodeEdit *>(w))
            e->applyLook();
}

bool CodeEdit::lineNumbersOn()
{
    return s_lineNumbers;
}
bool CodeEdit::whitespaceOn()
{
    return s_whitespace;
}
bool CodeEdit::wrapOn()
{
    return s_wrap;
}

#define CODEEDIT_SETTER(name, var)                                                                 \
    void CodeEdit::name(bool on)                                                                   \
    {                                                                                              \
        var = on;                                                                                  \
        for (QWidget *w : QApplication::allWidgets())                                              \
            if (auto *e = qobject_cast<CodeEdit *>(w))                                             \
                e->applyLook();                                                                    \
    }
CODEEDIT_SETTER(setLineNumbersOn, s_lineNumbers)
CODEEDIT_SETTER(setWhitespaceOn, s_whitespace)
CODEEDIT_SETTER(setWrapOn, s_wrap)
#undef CODEEDIT_SETTER

// ---- construction ----------------------------------------------------------------------------------
CodeEdit::CodeEdit(ScriptingEnv *env, QWidget *parent, const QString &name)
    : QsciScintilla(parent), scripted(env)
{
    setObjectName(name);
    QObject *ctx = parent ? static_cast<QObject *>(parent) : static_cast<QObject *>(this);
    myScript = scriptEnv->newScript("", ctx, name);
    myScript->setParent(this);
    connect(myScript, SIGNAL(error(const QString &, const QString &, int)), this,
            SLOT(insertErrorMsg(const QString &)));
    connect(myScript, SIGNAL(print(const QString &)), this, SLOT(scriptPrint(const QString &)));

    setUtf8(true);
    setEolMode(EolUnix);
    setIndentationsUseTabs(false);
    setTabWidth(4);
    setAutoIndent(true);
    setBackspaceUnindents(true);
    setIndentationGuides(true);
    setBraceMatching(SloppyBraceMatch);
    setCaretLineVisible(true);
    setFolding(BoxedTreeFoldStyle, 2);
    setMarginWidth(1, 0);
    setMarginLineNumbers(0, true);

    // several cursors: Ctrl+click adds one, typing and pasting go to all of them
    SendScintilla(SCI_SETMULTIPLESELECTION, 1);
    SendScintilla(SCI_SETADDITIONALSELECTIONTYPING, 1);
    SendScintilla(SCI_SETMULTIPASTE, 1);
    SendScintilla(SCI_SETADDITIONALCARETSVISIBLE, 1);
    SendScintilla(SCI_SETVIRTUALSPACEOPTIONS, 1); // rectangular selection (Alt+drag) beyond line ends

    d_marker_ok = markerDefine(Background);
    d_marker_err = markerDefine(Background);
    d_marker_run = markerDefine(Background);

    functionsMenu = new QMenu(this);
    connect(functionsMenu, SIGNAL(triggered(QAction *)), this, SLOT(insertFunction(QAction *)));

    connect(this, &QsciScintilla::SCN_MODIFIED, this,
            [this](int pos, int type, const char *text, int len, int linesAdded, int line, int, int,
                   int, int) { onModified(pos, type, text, len, linesAdded, line); });
    connect(this, &QsciScintilla::linesChanged, this, &CodeEdit::updateLineNumberWidth);
    connect(this, &QsciScintilla::SCN_ZOOM, this, &CodeEdit::updateLineNumberWidth);

    setNoteName(name);
}

void CodeEdit::setNoteName(const QString &name)
{
    const QString n = name.toLower();
    if (n.endsWith(".py"))
        d_kind = Python;
    else if (n.endsWith(".md") || n.endsWith(".markdown"))
        d_kind = Markdown;
    else
        d_kind = Plain;
    setupLexer();
    applyLook();
}

void CodeEdit::setAutoexecTint(bool on)
{
    d_autoexec_tint = on;
    applyTheme();
}

void CodeEdit::customEvent(QEvent *e)
{
    if (e->type() == SCRIPTING_CHANGE_EVENT) {
        scriptingChangeEvent((ScriptingChangeEvent *)e);
        setupLexer();
        applyLook();
        QObject *ctx = myScript ? const_cast<QObject *>(myScript->context()) : parent();
        if (myScript)
            myScript->release();
        myScript = scriptEnv->newScript("", ctx ? ctx : static_cast<QObject *>(this), objectName());
        myScript->setParent(this);
        connect(myScript, SIGNAL(error(const QString &, const QString &, int)), this,
                SLOT(insertErrorMsg(const QString &)));
        connect(myScript, SIGNAL(print(const QString &)), this, SLOT(scriptPrint(const QString &)));
    }
}

void CodeEdit::changeEvent(QEvent *e)
{
    QsciScintilla::changeEvent(e);
    if (e->type() == QEvent::PaletteChange || e->type() == QEvent::ApplicationPaletteChange)
        applyTheme();
}

// ---- look --------------------------------------------------------------------------------------------
void CodeEdit::setupLexer()
{
    const bool python = (d_kind == Python)
            || (d_kind == Plain && scriptEnv->objectName().compare("Python", Qt::CaseInsensitive) == 0);
    if (python) {
        if (!qobject_cast<QsciLexerPython *>(lexer())) {
            auto *lx = new QsciLexerPython(this);
            lx->setIndentationWarning(QsciLexerPython::NoWarning);
            lx->setFoldComments(true);
            setLexer(lx);
        }
    } else if (QsciLexer *old = lexer()) {
        setLexer(nullptr);
        delete old;
    }
}

void CodeEdit::updateLineNumberWidth()
{
    if (s_lineNumbers) {
        // at least two digits, so that the text does not jump at the tenth line
        const QByteArray widest(qMax(2, int(QString::number(lines()).size())), '9');
        const int digits = SendScintilla(SCI_TEXTWIDTH, STYLE_LINENUMBER, widest.constData());
        setMarginWidth(0, digits + 10);
    } else
        setMarginWidth(0, 0);
}

void CodeEdit::applyLook()
{
    const QFont f = editorFont();
    setFont(f);
    setMarginsFont(f);
    if (lexer()) {
        lexer()->setFont(f);
        QFont bold = f;
        bold.setBold(true);
        lexer()->setFont(bold, QsciLexerPython::Keyword);
        lexer()->setFont(bold, QsciLexerPython::ClassName);
        lexer()->setFont(bold, QsciLexerPython::FunctionMethodName);
        QFont italic = f;
        italic.setItalic(true);
        lexer()->setFont(italic, QsciLexerPython::Comment);
        lexer()->setFont(italic, QsciLexerPython::CommentBlock);
    }
    updateLineNumberWidth();
    setWhitespaceVisibility(s_whitespace ? WsVisible : WsInvisible);
    setWrapMode(s_wrap ? WrapWord : WrapNone);
    applyTheme();
}

void CodeEdit::applyTheme()
{
    const QPalette p = QApplication::palette();
    QColor bg = p.color(QPalette::Base);
    const QColor fg = p.color(QPalette::Text);
    const bool dark = bg.lightness() < 128;
    if (d_autoexec_tint)
        bg = dark ? QColor(66, 58, 28) : QColor(255, 239, 185);

    if (lexer()) {
        lexer()->setPaper(bg);
        lexer()->setColor(fg);
        const QColor kw = dark ? QColor(86, 156, 214) : QColor(0, 0, 192);
        const QColor num = dark ? QColor(181, 206, 168) : QColor(176, 80, 0);
        const QColor str = dark ? QColor(206, 145, 120) : QColor(160, 32, 32);
        const QColor com = dark ? QColor(106, 153, 85) : QColor(100, 120, 100);
        const QColor def = dark ? QColor(220, 220, 170) : QColor(0, 96, 0);
        lexer()->setColor(com, QsciLexerPython::Comment);
        lexer()->setColor(com, QsciLexerPython::CommentBlock);
        lexer()->setColor(num, QsciLexerPython::Number);
        for (int s : { QsciLexerPython::DoubleQuotedString, QsciLexerPython::SingleQuotedString,
                       QsciLexerPython::TripleSingleQuotedString,
                       QsciLexerPython::TripleDoubleQuotedString,
                       QsciLexerPython::DoubleQuotedFString, QsciLexerPython::SingleQuotedFString,
                       QsciLexerPython::TripleSingleQuotedFString,
                       QsciLexerPython::TripleDoubleQuotedFString })
            lexer()->setColor(str, s);
        lexer()->setColor(QColor(220, 60, 60), QsciLexerPython::UnclosedString);
        lexer()->setColor(kw, QsciLexerPython::Keyword);
        lexer()->setColor(def, QsciLexerPython::ClassName);
        lexer()->setColor(def, QsciLexerPython::FunctionMethodName);
        lexer()->setColor(def, QsciLexerPython::HighlightedIdentifier);
        lexer()->setColor(dark ? QColor(220, 220, 170) : QColor(128, 0, 128), QsciLexerPython::Decorator);
        lexer()->setColor(fg, QsciLexerPython::Operator);
        lexer()->setColor(fg, QsciLexerPython::Identifier);
        lexer()->setColor(fg, QsciLexerPython::Default);
    }
    setPaper(bg);
    setColor(fg);
    setCaretForegroundColor(fg);
    setCaretLineBackgroundColor(dark ? bg.lighter(135) : bg.darker(106));
    const QColor margin = dark ? bg.lighter(125) : bg.darker(104);
    setMarginsBackgroundColor(margin);
    setMarginsForegroundColor(dark ? QColor(135, 135, 135) : QColor(120, 120, 120));
    setFoldMarginColors(margin, margin);
    const QColor foldFg = dark ? QColor(180, 180, 180) : QColor(90, 90, 90);
    const QColor foldBg = dark ? bg.lighter(145) : bg.darker(110);
    for (int m : { SC_MARKNUM_FOLDER, SC_MARKNUM_FOLDEROPEN, SC_MARKNUM_FOLDERSUB,
                   SC_MARKNUM_FOLDERTAIL, SC_MARKNUM_FOLDEREND, SC_MARKNUM_FOLDEROPENMID,
                   SC_MARKNUM_FOLDERMIDTAIL }) {
        SendScintilla(SCI_MARKERSETFORE, m, foldBg);
        SendScintilla(SCI_MARKERSETBACK, m, foldFg);
    }
    setSelectionBackgroundColor(p.color(QPalette::Highlight));
    setSelectionForegroundColor(p.color(QPalette::HighlightedText));
    setWhitespaceForegroundColor(dark ? QColor(95, 95, 95) : QColor(185, 185, 185));
    setIndentationGuidesForegroundColor(dark ? QColor(70, 70, 70) : QColor(215, 215, 215));
    setIndentationGuidesBackgroundColor(bg);
    setMatchedBraceBackgroundColor(dark ? QColor(60, 90, 130) : QColor(190, 215, 250));
    setMatchedBraceForegroundColor(fg);
    setUnmatchedBraceBackgroundColor(dark ? QColor(130, 45, 45) : QColor(255, 195, 195));
    setUnmatchedBraceForegroundColor(fg);
    setMarkerBackgroundColor(QColor(80, 200, 100, dark ? 70 : 100), d_marker_ok);
    setMarkerBackgroundColor(QColor(230, 80, 70, dark ? 80 : 100), d_marker_err);
    setMarkerBackgroundColor(QColor(230, 180, 60, dark ? 60 : 90), d_marker_run);
}

// ---- helpers on positions and lines ----------------------------------------------------------------
int CodeEdit::lineStart(int line) const
{
    return int(SendScintilla(SCI_POSITIONFROMLINE, line));
}

int CodeEdit::lineEnd(int line) const
{
    return int(SendScintilla(SCI_GETLINEENDPOSITION, line));
}

void CodeEdit::selectedLines(int *first, int *last) const
{
    if (hasSelectedText()) {
        int l1, i1, l2, i2;
        getSelection(&l1, &i1, &l2, &i2);
        if (i2 == 0 && l2 > l1)
            --l2; // the selection ends at the start of a line: that line is not in it
        *first = l1;
        *last = l2;
    } else {
        int l, i;
        getCursorPosition(&l, &i);
        *first = *last = l;
    }
}

QString CodeEdit::textOfLines(int first, int last) const
{
    return text(lineStart(first), lineEnd(last));
}

bool CodeEdit::isCellMarker(int line) const
{
    static const QRegularExpression re = cellMarkerRe();
    return re.match(text(line)).hasMatch();
}

void CodeEdit::cellLines(int line, int *first, int *last, int *next) const
{
    int f = line;
    while (f >= 0 && !isCellMarker(f))
        --f;
    *first = f + 1;
    int e = *first;
    while (e < lines() && !isCellMarker(e))
        ++e;
    if (next)
        *next = (e < lines()) ? e : -1;
    *last = e - 1;
}

void CodeEdit::clearCellOutput(int first, int last)
{
    beginUndoAction();
    for (int n = last; n >= first; --n) {
        if (n < 0 || n >= lines() || !text(n).startsWith("#>"))
            continue;
        int from = lineStart(n), to;
        if (n + 1 < lines())
            to = lineStart(n + 1);
        else {
            to = lineEnd(n);
            if (n > 0)
                from = lineEnd(n - 1); // the last line: take the line break before it along
        }
        SendScintilla(SCI_DELETERANGE, from, to - from);
    }
    endUndoAction();
}

void CodeEdit::markLines(int first, int last, bool ok)
{
    for (int n = first; n <= last && n < lines(); ++n) {
        markerDelete(n, d_marker_ok);
        markerDelete(n, d_marker_err);
        markerAdd(n, ok ? d_marker_ok : d_marker_err);
    }
}

void CodeEdit::onModified(int pos, int type, const char *, int len, int, int line)
{
    for (ConsoleRun &r : d_runs) {
        if ((type & SC_MOD_INSERTTEXT) && pos <= r.pos)
            r.pos += len;
        else if ((type & SC_MOD_DELETETEXT) && pos < r.pos)
            r.pos = qMax(pos, r.pos - len);
    }
    if (d_changing)
        return;
    if (type & (SC_MOD_INSERTTEXT | SC_MOD_DELETETEXT)) { // edited code is no longer "run"
        markerDelete(line, d_marker_ok);
        markerDelete(line, d_marker_err);
    }
}

void CodeEdit::insertAtPrint(const QString &s)
{
    const QByteArray u = s.toUtf8();
    SendScintilla(SCI_INSERTTEXT, d_print_pos, u.constData());
    d_print_pos += u.size();
}

void CodeEdit::insertPlainText(const QString &s)
{
    replaceSelectedText(s);
}

// ---- running -----------------------------------------------------------------------------------------
void CodeEdit::execute()
{
    if (d_kind == Markdown) // a text, not code: the menu of the program has the keys too
        return;
    int a, b;
    selectedLines(&a, &b);
    runLines(a, b);
}

void CodeEdit::runLines(int first, int last, bool cell)
{
    if (d_in_console) {
        runInConsole(first, last);
        return;
    }
    d_cell_run = cell;
    d_line_start = true;
    myScript->setName(QString("<%1:%2>").arg(objectName()).arg(first + 1));
    myScript->setCode(textOfLines(first, last));
    d_changing = true; // the lines we write are not "edits" of the code
    beginUndoAction();
    d_print_pos = lineEnd(last);
    insertAtPrint("\n");
    myScript->exec();
    endUndoAction();
    d_changing = false;
    d_cell_run = false;
    markLines(first, last, !d_error);
    d_error = false;
}

// ---- the kernel of the console ----------------------------------------------------------------------
static QHash<int, QPointer<CodeEdit>> s_runs; // the notes that wait for the output of a run
static const int maxOutputLines = 5000;

void CodeEdit::runInConsole(int first, int last)
{
    while (last > first && text(last).trimmed().isEmpty())
        --last;
    const QString code = textOfLines(first, last);
    if (code.trimmed().isEmpty())
        return;
    // the output of the previous run stands right below the code
    int old = last;
    while (old + 1 < lines() && text(old + 1).startsWith("#>"))
        ++old;
    d_changing = true;
    if (old > last)
        clearCellOutput(last + 1, old);
    d_changing = false;

    static int count = 0;
    ConsoleRun r;
    r.id = ++count;
    r.pos = lineEnd(last);
    for (int n = first; n <= last; ++n) {
        markerDelete(n, d_marker_ok);
        markerDelete(n, d_marker_err);
        r.markers << markerAdd(n, d_marker_run);
    }
    d_runs << r;
    s_runs[r.id] = this;
    emit consoleRunsChanged(d_runs.size());
    emit consoleRunRequested(r.id, code);
}

void CodeEdit::consoleOutput(int id, const QString &text)
{
    CodeEdit *e = s_runs.value(id);
    if (!e)
        return;
    for (int i = 0; i < e->d_runs.size(); ++i) {
        ConsoleRun &r = e->d_runs[i];
        if (r.id != id)
            continue;
        QString s;
        for (const QChar c : text) {
            if (r.lines > maxOutputLines)
                break;
            if (r.lineStart) {
                r.lineStart = false;
                if (++r.lines > maxOutputLines) {
                    s += "\n#> ...";
                    break;
                }
                s += c == '\n' ? "\n#>" : "\n#> ";
            }
            if (c == '\n')
                r.lineStart = true;
            else if (!c.isNull())
                s += c;
        }
        if (s.isEmpty())
            return;
        e->d_changing = true; // not an edit of the code; onModified() moves r.pos behind the text
        e->SendScintilla(SCI_INSERTTEXT, r.pos, s.toUtf8().constData());
        e->d_changing = false;
        return;
    }
}

void CodeEdit::consoleFinished(int id, bool ok)
{
    CodeEdit *e = s_runs.take(id);
    if (!e)
        return;
    for (int i = 0; i < e->d_runs.size(); ++i) {
        if (e->d_runs[i].id != id)
            continue;
        const ConsoleRun r = e->d_runs.takeAt(i);
        for (int h : r.markers) {
            const int n = e->markerLine(h);
            e->markerDeleteHandle(h);
            if (n >= 0)
                e->markerAdd(n, ok ? e->d_marker_ok : e->d_marker_err);
        }
        emit e->consoleRunsChanged(e->d_runs.size());
        return;
    }
}

void CodeEdit::executeCell()
{
    if (d_kind == Markdown) // a text, not code: the menu of the program has the keys too
        return;
    int l, i;
    getCursorPosition(&l, &i);
    int first, last;
    cellLines(l, &first, &last);
    clearCellOutput(first, last);
    cellLines(qMin(first, qMax(0, lines() - 1)), &first, &last);
    if (last < first || textOfLines(first, last).trimmed().isEmpty())
        return;
    runLines(first, last, true);
}

void CodeEdit::executeCellAndAdvance()
{
    if (d_kind == Markdown) // a text, not code: the menu of the program has the keys too
        return;
    int l, i;
    getCursorPosition(&l, &i);
    int first, last, next;
    cellLines(l, &first, &last);
    clearCellOutput(first, last);
    cellLines(qMin(first, qMax(0, lines() - 1)), &first, &last, &next);
    const int before = lines();
    if (last >= first && !textOfLines(first, last).trimmed().isEmpty())
        runLines(first, last, true);
    if (next >= 0) { // the marker below moved down by the lines that the run inserted
        int m = next + (lines() - before);
        if (m + 1 < lines())
            ++m;
        setCursorPosition(m, 0);
        ensureLineVisible(m);
    }
}

void CodeEdit::sendToIPython()
{
    QString code;
    if (hasSelectedText())
        code = selectedText();
    else {
        int l, i;
        getCursorPosition(&l, &i);
        int first, last;
        cellLines(l, &first, &last);
        if (last >= first)
            code = textOfLines(first, last);
    }
    if (!code.trimmed().isEmpty())
        emit ipythonRequested(code);
}

bool CodeEdit::executeAll()
{
    if (d_kind == Markdown) // a text, not code: the menu of the program has the keys too
        return true;
    if (d_in_console) {
        int last = lines() - 1;
        while (last > 0 && (text(last).trimmed().isEmpty() || text(last).startsWith("#>")))
            --last;
        runInConsole(0, last);
        return true;
    }
    d_cell_run = false;
    d_error = false;
    d_needs_newline = true;
    myScript->setName(QString("<%1>").arg(objectName()));
    myScript->setCode(text());
    d_changing = true;
    beginUndoAction();
    d_print_pos = int(SendScintilla(SCI_GETLENGTH));
    const bool ok = myScript->exec();
    endUndoAction();
    d_needs_newline = false;
    d_changing = false;
    return ok;
}

void CodeEdit::evaluate()
{
    if (d_kind == Markdown) // a text, not code: the menu of the program has the keys too
        return;
    int first, last;
    selectedLines(&first, &last);
    if (d_in_console) { // the value of the last line is shown there anyway
        runInConsole(first, last);
        return;
    }
    myScript->setName(QString("<%1:%2>").arg(objectName()).arg(first + 1));
    myScript->setCode(textOfLines(first, last));
    d_changing = true;
    beginUndoAction();
    d_print_pos = lineEnd(last);
    insertAtPrint("\n");
    const QVariant res = myScript->eval();
    if (res.isValid() && !res.isNull() && res.canConvert<QString>()) {
        QString strVal = res.toString();
        strVal.replace("\n", "\n#> ");
        insertAtPrint("\n");
        if (!strVal.isEmpty())
            insertAtPrint("#> " + strVal + "\n");
    }
    endUndoAction();
    d_changing = false;
    markLines(first, last, !d_error);
    d_error = false;
}

void CodeEdit::insertErrorMsg(const QString &message)
{
    if (d_needs_newline) {
        insertAtPrint("\n");
        d_needs_newline = false;
    }
    QString err = message;
    err.prepend("\n").replace("\n", "\n#> ");
    const int start = d_print_pos;
    insertAtPrint(err);
    SendScintilla(SCI_SETSEL, start, d_print_pos); // selected, so that it can be deleted at once
    d_error = true;
}

void CodeEdit::scriptPrint(const QString &text)
{
    if (d_needs_newline && !text.isEmpty()) {
        insertAtPrint("\n");
        d_needs_newline = false;
    }
    if (!d_cell_run) {
        insertAtPrint(text);
        return;
    }
    // the output of a cell becomes comment lines, so that running the cell again is harmless
    const QStringList parts = text.split('\n');
    for (int i = 0; i < parts.size(); ++i) {
        if (!parts[i].isEmpty()) {
            if (d_line_start)
                insertAtPrint("#> ");
            insertAtPrint(parts[i]);
            d_line_start = false;
        }
        if (i < parts.size() - 1) {
            insertAtPrint("\n");
            d_line_start = true;
        }
    }
}

// ---- editing commands ----------------------------------------------------------------------------------
void CodeEdit::toggleComment()
{
    int first, last;
    selectedLines(&first, &last);
    bool allCommented = true, any = false;
    for (int n = first; n <= last; ++n) {
        const QString t = text(n).trimmed();
        if (t.isEmpty())
            continue;
        any = true;
        if (!t.startsWith('#'))
            allCommented = false;
    }
    if (!any)
        return;
    beginUndoAction();
    for (int n = first; n <= last; ++n) {
        if (text(n).trimmed().isEmpty())
            continue;
        const int pos = int(SendScintilla(SCI_GETLINEINDENTPOSITION, n));
        if (allCommented) {
            const QString rest = text(pos, lineEnd(n));
            SendScintilla(SCI_DELETERANGE, pos, rest.startsWith("# ") ? 2 : 1);
        } else {
            SendScintilla(SCI_INSERTTEXT, pos, "# ");
        }
    }
    endUndoAction();
}

void CodeEdit::moveLinesUp()
{
    SendScintilla(SCI_MOVESELECTEDLINESUP);
}

void CodeEdit::moveLinesDown()
{
    SendScintilla(SCI_MOVESELECTEDLINESDOWN);
}

void CodeEdit::duplicateLines()
{
    SendScintilla(hasSelectedText() ? SCI_SELECTIONDUPLICATE : SCI_LINEDUPLICATE);
}

void CodeEdit::chooseFont()
{
    bool ok;
    const QFont f = askFont(&ok, editorFont(), this);
    if (ok)
        setEditorFont(f);
}

void CodeEdit::insertFunction(const QString &fname)
{
    const QString marked = selectedText();
    if (fname.contains('?')) { // the condition is not a function
        replaceSelectedText("(" + marked + ")?():()");
        return;
    }
    replaceSelectedText(fname + "(" + marked + ")");
    if (marked.isEmpty()) { // nothing selected: the cursor goes between the brackets
        int l, i;
        getCursorPosition(&l, &i);
        setCursorPosition(l, i - 1);
    }
}

void CodeEdit::insertFunction(QAction *action)
{
    insertFunction(scriptEnv->mathFunctions()[action->data().toInt()]);
}

void CodeEdit::keyPressEvent(QKeyEvent *e)
{
    const Qt::KeyboardModifiers m = e->modifiers() & ~Qt::KeypadModifier;
    const bool ret = (e->key() == Qt::Key_Return || e->key() == Qt::Key_Enter);
    if (d_kind != Markdown) {
        if (ret && m == Qt::ShiftModifier) {
            executeCellAndAdvance();
            return;
        }
        if (ret && m == Qt::AltModifier) {
            executeCell();
            return;
        }
        if (ret && m == (Qt::ControlModifier | Qt::AltModifier)) {
            sendToIPython();
            return;
        }
        if (ret && m == Qt::ControlModifier) {
            evaluate();
            return;
        }
        if (e->key() == Qt::Key_J && m == Qt::ControlModifier) {
            execute();
            return;
        }
        if (e->key() == Qt::Key_J && m == (Qt::ControlModifier | Qt::ShiftModifier)) {
            executeAll();
            return;
        }
        if (e->key() == Qt::Key_Slash && m == Qt::ControlModifier) {
            toggleComment();
            return;
        }
    }
    if (d_kind == Markdown && (e->key() == Qt::Key_J || e->key() == Qt::Key_Slash)
        && (m == Qt::ControlModifier || m == (Qt::ControlModifier | Qt::ShiftModifier)))
        return; // keys of code: here Ctrl+J would be typed as a line break
    if (e->key() == Qt::Key_Up && m == Qt::AltModifier) {
        moveLinesUp();
        return;
    }
    if (e->key() == Qt::Key_Down && m == Qt::AltModifier) {
        moveLinesDown();
        return;
    }
    QsciScintilla::keyPressEvent(e);
}

// ---- the context menu: only what fits the kind of the note ---------------------------------------------
void CodeEdit::contextMenuEvent(QContextMenuEvent *e)
{
    QMenu menu(this);
    auto act = [&](QMenu &m, const QString &t, auto slot, bool enabled = true) {
        QAction *a = m.addAction(t, this, slot);
        a->setEnabled(enabled);
        return a;
    };
    const bool code = (d_kind != Markdown);

    act(menu, tr("&Undo") + "\tCtrl+Z", [this]() { undo(); }, isUndoAvailable());
    act(menu, tr("&Redo") + "\tCtrl+Y", [this]() { redo(); }, isRedoAvailable());
    menu.addSeparator();
    act(menu, tr("Cu&t") + "\tCtrl+X", [this]() { cut(); }, hasSelectedText());
    act(menu, tr("&Copy") + "\tCtrl+C", [this]() { copy(); }, hasSelectedText());
    act(menu, tr("&Paste") + "\tCtrl+V", [this]() { paste(); });
    act(menu, tr("Select &All") + "\tCtrl+A", [this]() { selectAll(); });
    act(menu, tr("Find...") + "\tCtrl+F", [this]() { emit findRequested(false); });
    act(menu, tr("Replace...") + "\tCtrl+H", [this]() { emit findRequested(true); });
    menu.addSeparator();
    if (code)
        act(menu, tr("Toggle &comment") + "\tCtrl+/", [this]() { toggleComment(); });
    act(menu, tr("&Duplicate line") + "\tCtrl+D", [this]() { duplicateLines(); });
    act(menu, tr("Move line &up") + "\tAlt+Up", [this]() { moveLinesUp(); });
    act(menu, tr("Move line d&own") + "\tAlt+Down", [this]() { moveLinesDown(); });
    act(menu, tr("&Indent") + "\tTab", [this]() { SendScintilla(SCI_TAB); });
    act(menu, tr("Out&dent") + "\tShift+Tab", [this]() { SendScintilla(SCI_BACKTAB); });

    if (code) {
        menu.addSeparator();
        act(menu, tr("E&xecute") + "\tCtrl+J", [this]() { execute(); });
        act(menu, tr("Execute &All") + "\tCtrl+Shift+J", [this]() { executeAll(); });
        act(menu, tr("&Evaluate Expression") + "\tCtrl+Return", [this]() { evaluate(); });
        act(menu, tr("Run &Cell") + "\tAlt+Return", [this]() { executeCell(); });
        act(menu, tr("Run Cell and &Advance") + "\tShift+Return", [this]() { executeCellAndAdvance(); });
        if (auto *note = qobject_cast<Note *>(parent() ? parent()->parent() : nullptr)) {
            if (note->consoleAvailable())
                act(menu, tr("Send to &IPython Console") + "\tCtrl+Alt+Return", [this]() { sendToIPython(); });
            QAction *a = menu.addAction(tr("Auto&exec"));
            a->setCheckable(true);
            a->setChecked(note->autoexec());
            connect(a, &QAction::toggled, note, &Note::setAutoexec);
        }
    }

    menu.addSeparator();
    QMenu *view = menu.addMenu(tr("&View"));
    act(*view, tr("&Font..."), [this]() { chooseFont(); });
    act(*view, tr("&Larger") + "\tCtrl++", [this]() {
        zoomTo(0);
        QFont f = editorFont();
        int ps = f.pointSize() > 0 ? f.pointSize() : 10;
        f.setPointSize(qMin(48, ps + 1));
        setEditorFont(f);
    });
    act(*view, tr("&Smaller") + "\tCtrl+-", [this]() {
        zoomTo(0);
        QFont f = editorFont();
        int ps = f.pointSize() > 0 ? f.pointSize() : 10;
        f.setPointSize(qMax(6, ps - 1));
        setEditorFont(f);
    });
    act(*view, tr("&Reset size"), [this]() {
        zoomTo(0);
        QFont f = editorFont();
        f.setPointSize(10);
        setEditorFont(f);
    });
    view->addSeparator();
    auto check = [&](const QString &t, bool on, void (*setter)(bool)) {
        QAction *a = view->addAction(t);
        a->setCheckable(true);
        a->setChecked(on);
        connect(a, &QAction::toggled, [setter](bool v) { setter(v); });
    };
    check(tr("Line &numbers"), s_lineNumbers, &CodeEdit::setLineNumbersOn);
    check(tr("Show &invisible characters"), s_whitespace, &CodeEdit::setWhitespaceOn);
    check(tr("&Wrap long lines"), s_wrap, &CodeEdit::setWrapOn);

    menu.addSeparator();
    act(menu, tr("&Print"), [this]() { print(); });
    act(menu, tr("&Import"), [this]() { importASCII(); });
    act(menu, tr("&Export"), [this]() { exportASCII(); });

    // the math functions of the scripting language: for muParser notes, not for Python code
    const bool pythonCode = (d_kind == Python) || scriptEnv->objectName().compare("Python", Qt::CaseInsensitive) == 0;
    if (code && !pythonCode) {
        qDeleteAll(functionsMenu->findChildren<QMenu *>(Qt::FindDirectChildrenOnly)); // clear() keeps them
        functionsMenu->clear();
        const QStringList flist = scriptEnv->mathFunctions();
        QMenu *submenu = nullptr;
        for (int i = 0; i < flist.size(); i++) {
            QString part;
            if ((i == 0 || flist[i - 1][0] != flist[i][0])
                && (i == flist.size() - 1 || flist[i + 1][0] != flist[i][0]))
                part = "";
            else
                part = flist[i].left(1);
            QAction *a;
            if (!part.isEmpty()) {
                if (!submenu || part != submenu->title())
                    submenu = functionsMenu->addMenu(part);
                a = submenu->addAction(flist[i]);
            } else
                a = functionsMenu->addAction(flist[i]);
            a->setData(i);
            a->setWhatsThis(scriptEnv->mathFunctionDoc(flist[i]));
        }
        functionsMenu->setTitle(tr("&Functions"));
        menu.addMenu(functionsMenu);
    }

    menu.exec(e->globalPos());
}

// ---- printing, import and export ------------------------------------------------------------------------
void CodeEdit::print()
{
    QsciPrinter printer;
    printer.setColorMode(QPrinter::GrayScale);
    if (choosePrinter(printer, this))
        printer.printRange(this);
}

void CodeEdit::exportPDF(const QString &fileName)
{
    QsciPrinter printer;
    printer.setColorMode(QPrinter::GrayScale);
    printer.setCreator("SciDAVis");
    printer.setOutputFormat(QPrinter::PdfFormat);
    printer.setOutputFileName(fileName);
    printer.printRange(this);
}

QString CodeEdit::importASCII(const QString &filename)
{
    QString filter = tr("Text") + " (*.txt *.TXT);;";
    filter += scriptEnv->fileFilter();
    filter += tr("Jupyter notebook") + " (*.ipynb);;";
    filter += tr("All Files") + " (*)";

    QString f = filename;
    if (f.isEmpty())
        f = QFileDialog::getOpenFileName(this, tr("Import Text From File"), QString(), filter, 0);
    if (f.isEmpty())
        return QString();
    QFile file(f);
    if (!file.open(QIODevice::ReadOnly)) {
        QMessageBox::critical(this, tr("Error Opening File"),
                              tr("Could not open file \"%1\" for reading.").arg(f));
        return QString();
    }
    if (f.endsWith(".ipynb", Qt::CaseInsensitive)) {
        QString error;
        const QString cells = Notebook::toNote(file.readAll(), d_kind == Markdown, &error);
        if (!error.isEmpty()) {
            QMessageBox::critical(this, tr("Error Opening File"), f + "\n\n" + error);
            return QString();
        }
        replaceSelectedText(cells);
        return f;
    }
    QTextStream s(&file);
    s.setEncoding(QStringConverter::Utf8);
    QString all;
    while (!s.atEnd())
        all += s.readLine() + "\n";
    file.close();
    replaceSelectedText(all);
    return f;
}

QString CodeEdit::exportASCII(const QString &filename)
{
    QString filter = tr("Text") + " (*.txt *.TXT);;";
    filter += scriptEnv->fileFilter();
    filter += tr("Jupyter notebook") + " (*.ipynb);;";
    filter += tr("All Files") + " (*)";

    QString selectedFilter;
    QString fn = filename;
    if (fn.isEmpty())
        fn = QFileDialog::getSaveFileName(this, tr("Save Text to File"), QString(), filter,
                                          &selectedFilter, QFileDialog::DontResolveSymlinks);
    if (fn.isEmpty())
        return fn;

    if (!QFileInfo(fn).fileName().contains(".")) {
        if (selectedFilter.contains(".txt"))
            fn.append(".txt");
        else if (selectedFilter.contains(".py"))
            fn.append(".py");
        else if (selectedFilter.contains(".ipynb"))
            fn.append(".ipynb");
    }
    QByteArray notebook;
    if (fn.endsWith(".ipynb", Qt::CaseInsensitive)) {
        QFile old(fn);
        notebook = Notebook::fromNote(text(), d_kind == Markdown, old.open(QIODevice::ReadOnly) ? old.readAll() : QByteArray());
    }
    QFile f(fn);
    if (!f.open(QIODevice::WriteOnly)) {
        QMessageBox::critical(nullptr, tr("File Save Error"),
                              tr("Could not write to file: <br><h4> %1 </h4><p>Please verify "
                                 "that you have the right to write to this location!")
                                      .arg(fn));
        return QString();
    }
    if (!notebook.isEmpty()) {
        const bool written = f.write(notebook) == notebook.size() && f.flush();
        if (!written)
            QMessageBox::critical(nullptr, tr("File Save Error"), fn + "\n\n" + f.errorString());
        return written ? fn : QString();
    }
    QTextStream t(&f);
    t.setEncoding(QStringConverter::Utf8);
    t << text();
    f.close();
    return fn;
}
