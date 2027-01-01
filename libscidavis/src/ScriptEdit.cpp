/***************************************************************************
    File                 : ScriptEdit.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief,
                           Tilman Benkert,
                           Knut Franke
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net,
                           knut.franke*gmx.de
    Description          : Editor widget for scripting code

 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *  This program is free software; you can redistribute it and/or modify   *
 *  it under the terms of the GNU General Public License as published by   *
 *  the Free Software Foundation; either version 2 of the License, or      *
 *  (at your option) any later version.                                    *
 *                                                                         *
 *  This program is distributed in the hope that it will be useful,        *
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of         *
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the          *
 *  GNU General Public License for more details.                           *
 *                                                                         *
 *   You should have received a copy of the GNU General Public License     *
 *   along with this program; if not, write to the Free Software           *
 *   Foundation, Inc., 51 Franklin Street, Fifth Floor,                    *
 *   Boston, MA  02110-1301  USA                                           *
 *                                                                         *
 ***************************************************************************/
#include "ScriptEdit.h"
#include "ScriptHighlighter.h"
#include "Note.h"

#include <QAction>
#include <QApplication>
#include <QFontDatabase>
#include <QMenu>
#include "PrinterChoice.h"
#include <QPrinter>
#include <QMessageBox>
#include <QFileDialog>
#include <QTextStream>
#include <QStringConverter>
#include <QTextBlock>
#include <QKeyEvent>

static QFont &editorFontStore()
{
    static QFont f;
    static bool set = false;
    if (!set) {
        set = true;
        f = QFontDatabase::systemFont(QFontDatabase::FixedFont);
        const QStringList have = QFontDatabase::families();
        for (const char *name : { "JetBrains Mono", "Cascadia Mono", "Cascadia Code", "Consolas" })
            if (have.contains(QLatin1String(name))) {
                f.setFamily(QLatin1String(name));
                break;
            }
        f.setPointSize(10);
    }
    return f;
}

QFont ScriptEdit::editorFont()
{
    return editorFontStore();
}

void ScriptEdit::setEditorFont(const QFont &f)
{
    editorFontStore() = f;
    for (QWidget *w : QApplication::allWidgets())
        if (auto *e = qobject_cast<ScriptEdit *>(w))
            e->setFont(f);
}

ScriptEdit::ScriptEdit(ScriptingEnv *env, QWidget *parent, QString name)
    : QTextEdit(parent), scripted(env), d_error(false), d_changing_fmt(false)
{
    setObjectName(name);
    myScript = scriptEnv->newScript("", this, name);
    connect(myScript, SIGNAL(error(const QString &, const QString &, int)), this,
            SLOT(insertErrorMsg(const QString &)));
    connect(myScript, SIGNAL(print(const QString &)), this, SLOT(scriptPrint(const QString &)));

    d_highlighter = new ScriptHighlighter(document());
    d_highlighter->setLanguage(scriptEnv->objectName());

    setLineWrapMode(NoWrap);
    setAcceptRichText(false);
    setFont(editorFont());
    document()->setDocumentMargin(8); // the text does not touch the frame

    // no colour of its own: the line shows the colour of the field. (It used to copy the Base colour
    // at this moment, a white strip when the field was made before the dark theme was applied.)
    const bool dark = palette().color(QPalette::Base).lightness() < 128;
    d_fmt_default.setBackground(QBrush(Qt::NoBrush));
    d_fmt_success.setBackground(QBrush(dark ? QColor(36, 92, 48) : QColor(128, 255, 128)));
    d_fmt_failure.setBackground(QBrush(dark ? QColor(120, 42, 42) : QColor(255, 128, 128)));

    printCursor = textCursor();

    actionExecute = new QAction(tr("E&xecute"), this);
    actionExecute->setShortcut(tr("Ctrl+J"));
    connect(actionExecute, SIGNAL(triggered()), this, SLOT(execute()));

    actionExecuteAll = new QAction(tr("Execute &All"), this);
    actionExecuteAll->setShortcut(tr("Ctrl+Shift+J"));
    connect(actionExecuteAll, SIGNAL(triggered()), this, SLOT(executeAll()));

    actionEval = new QAction(tr("&Evaluate Expression"), this);
    actionEval->setShortcut(tr("Ctrl+Return"));
    connect(actionEval, SIGNAL(triggered()), this, SLOT(evaluate()));

    actionRunCell = new QAction(tr("Run &Cell"), this);
    actionRunCell->setShortcut(tr("Alt+Return"));
    connect(actionRunCell, SIGNAL(triggered()), this, SLOT(executeCell()));

    actionRunCellAdvance = new QAction(tr("Run Cell and &Advance"), this);
    actionRunCellAdvance->setShortcut(tr("Shift+Return"));
    connect(actionRunCellAdvance, SIGNAL(triggered()), this, SLOT(executeCellAndAdvance()));

    actionToIPython = new QAction(tr("Send to &IPython Console"), this);
    actionToIPython->setShortcut(tr("Ctrl+Alt+Return"));
    connect(actionToIPython, SIGNAL(triggered()), this, SLOT(sendToIPython()));

    actionPrint = new QAction(tr("&Print"), this);
    connect(actionPrint, SIGNAL(triggered()), this, SLOT(print()));

    actionImport = new QAction(tr("&Import"), this);
    connect(actionImport, SIGNAL(triggered()), this, SLOT(importASCII()));

    actionExport = new QAction(tr("&Export"), this);
    connect(actionExport, SIGNAL(triggered()), this, SLOT(exportASCII()));

    functionsMenu = new QMenu(this);
    Q_CHECK_PTR(functionsMenu);
    connect(functionsMenu, SIGNAL(triggered(QAction *)), this, SLOT(insertFunction(QAction *)));

    connect(document(), SIGNAL(contentsChange(int, int, int)), this,
            SLOT(handleContentsChange(int, int, int)));
}

void ScriptEdit::customEvent(QEvent *e)
{
    if (e->type() == SCRIPTING_CHANGE_EVENT) {
        scriptingChangeEvent((ScriptingChangeEvent *)e);
        d_highlighter->setLanguage(scriptEnv->objectName());
        myScript->release();
        myScript = scriptEnv->newScript("", this, objectName());
        connect(myScript, SIGNAL(error(const QString &, const QString &, int)), this,
                SLOT(insertErrorMsg(const QString &)));
        connect(myScript, SIGNAL(print(const QString &)), this, SLOT(scriptPrint(const QString &)));
    }
}

void ScriptEdit::keyPressEvent(QKeyEvent *e)
{
    if (e->key() == Qt::Key_Return || e->key() == Qt::Key_Enter) {
        const Qt::KeyboardModifiers m = e->modifiers() & ~Qt::KeypadModifier;
        if (m == Qt::ShiftModifier) {
            executeCellAndAdvance();
            return;
        } else if (m == Qt::AltModifier) {
            executeCell();
            return;
        } else if (m == (Qt::ControlModifier | Qt::AltModifier)) {
            sendToIPython();
            return;
        }
    }
    QTextEdit::keyPressEvent(e);
    if (e->key() == Qt::Key_Return)
        updateIndentation();
}

void ScriptEdit::contextMenuEvent(QContextMenuEvent *e)
{
    QMenu *menu = createStandardContextMenu();
    Q_CHECK_PTR(menu);

    menu->addAction(actionPrint);
    menu->addAction(actionImport);
    menu->addAction(actionExport);
    menu->addSeparator();

    menu->addAction(actionExecute);
    menu->addAction(actionExecuteAll);
    menu->addAction(actionEval);
    menu->addSeparator();
    menu->addAction(actionRunCell);
    menu->addAction(actionRunCellAdvance);
    menu->addAction(actionToIPython);
    menu->addSeparator();

    if (parent()->inherits("Note")) {
        Note *sp = (Note *)parent();
        QAction *actionAutoexec = new QAction(tr("Auto&exec"), menu);
        actionAutoexec->setCheckable(true);
        actionAutoexec->setChecked(sp->autoexec());
        connect(actionAutoexec, SIGNAL(toggled(bool)), sp, SLOT(setAutoexec(bool)));
        menu->addAction(actionAutoexec);
    }

    qDeleteAll(functionsMenu->findChildren<QMenu *>(Qt::FindDirectChildrenOnly)); // clear() keeps them
    functionsMenu->clear();
    functionsMenu->setTearOffEnabled(true);
    QStringList flist = scriptEnv->mathFunctions();
    QMenu *submenu = NULL;
    for (int i = 0; i < flist.size(); i++) {
        QAction *newAction;
        QString menupart;
        // group by text before "_" (would make sense if we renamed several functions...)
        /*if (flist[i].contains("_") || (i<flist.size()-1 && flist[i+1].split("_")[0]==flist[i]))
                menupart = flist[i].split("_")[0];
        else
                menupart = "";*/
        // group by first letter, avoiding submenus with only one entry
        if ((i == 0 || flist[i - 1][0] != flist[i][0])
            && (i == flist.size() - 1 || flist[i + 1][0] != flist[i][0]))
            menupart = "";
        else
            menupart = flist[i].left(1);
        if (!menupart.isEmpty()) {
            if (!submenu || menupart != submenu->title())
                submenu = functionsMenu->addMenu(menupart);
            newAction = submenu->addAction(flist[i]);
        } else
            newAction = functionsMenu->addAction(flist[i]);
        newAction->setData(i);
        newAction->setWhatsThis(scriptEnv->mathFunctionDoc(flist[i]));
    }
    functionsMenu->setTitle(tr("&Functions"));
    menu->addMenu(functionsMenu);

    menu->exec(e->globalPos());
    delete menu;
}

void ScriptEdit::insertErrorMsg(const QString &message)
{
    QString err = message;
    err.prepend("\n").replace("\n", "\n#> ");
    int start = printCursor.position();
    printCursor.insertText(err);
    printCursor.setPosition(start, QTextCursor::KeepAnchor);
    setTextCursor(printCursor);
    d_error = true;
}

void ScriptEdit::scriptPrint(const QString &text)
{
    if (!d_cell_run) {
        printCursor.insertText(text);
        return;
    }
    // output of a cell becomes comment lines, so that running the cell again is harmless
    const QStringList parts = text.split('\n');
    for (int i = 0; i < parts.size(); ++i) {
        if (!parts[i].isEmpty()) {
            if (d_line_start)
                printCursor.insertText("#> ");
            printCursor.insertText(parts[i]);
            d_line_start = false;
        }
        if (i < parts.size() - 1) {
            printCursor.insertText("\n");
            d_line_start = true;
        }
    }
}

void ScriptEdit::insertFunction(const QString &fname)
{
    QTextCursor cursor = textCursor();
    QString markedText = cursor.selectedText();
    if (fname.contains('?')) { // the condition is not a function
        const int start = cursor.selectionStart();
        cursor.insertText("(" + markedText + ")?():()");
        cursor.setPosition(start + 1 + (markedText.isEmpty() ? 0 : markedText.size() + 3));
        setTextCursor(cursor);
        return;
    }
    cursor.insertText(fname + "(" + markedText + ")");
    if (markedText.isEmpty()) {
        // if no text is selected, place cursor inside the ()
        // instead of after it
        cursor.movePosition(QTextCursor::PreviousCharacter, QTextCursor::MoveAnchor, 1);
        // the next line makes the selection visible to the user
        // (the line above only changes the selection in the
        // underlying QTextDocument)
        setTextCursor(cursor);
    }
}

void ScriptEdit::insertFunction(QAction *action)
{
    insertFunction(scriptEnv->mathFunctions()[action->data().toInt()]);
}

int ScriptEdit::lineNumber(int pos) const
{
    int n = 1;
    for (QTextBlock i = document()->begin(); !i.contains(pos) && i != document()->end();
         i = i.next())
        n++;
    return n;
}

void ScriptEdit::handleContentsChange(int position, int, int)
{
    if (d_changing_fmt)
        return; // otherwise we overwrite our own changes
    QTextCursor cursor = textCursor();
    cursor.setPosition(position);
    if (cursor.blockFormat().background().style() == Qt::NoBrush)
        return; // nothing to clean, and no step for Undo that does nothing
    cursor.mergeBlockFormat(d_fmt_default);
}

void ScriptEdit::execute()
{
    QTextCursor codeCursor = textCursor();
    if (codeCursor.selectedText().isEmpty()) {
        codeCursor.movePosition(QTextCursor::StartOfLine, QTextCursor::MoveAnchor);
        codeCursor.movePosition(QTextCursor::EndOfLine, QTextCursor::KeepAnchor);
    }
    runCursor(codeCursor);
}

void ScriptEdit::runCursor(QTextCursor codeCursor, bool cell)
{
    d_cell_run = cell;
    d_line_start = true;
    QString fname = "<%1:%2>";
    fname = fname.arg(objectName());
    fname = fname.arg(lineNumber(codeCursor.selectionStart()));

    myScript->setName(fname);
    myScript->setCode(codeCursor.selectedText().replace(QChar::ParagraphSeparator, "\n"));
    printCursor.setPosition(codeCursor.selectionEnd(), QTextCursor::MoveAnchor);
    printCursor.movePosition(QTextCursor::EndOfLine, QTextCursor::MoveAnchor);
    printCursor.insertText("\n");
    myScript->exec();
    d_cell_run = false;
    d_changing_fmt = true;
    if (d_error)
        codeCursor.mergeBlockFormat(d_fmt_failure);
    else
        codeCursor.mergeBlockFormat(d_fmt_success);
    d_changing_fmt = false;
    d_error = false;
}

void ScriptEdit::clearCellOutput(QTextCursor cell)
{
    // walk the blocks backwards so that removing one does not shift the others
    const int first = document()->findBlock(cell.selectionStart()).blockNumber();
    const int last = document()->findBlock(cell.selectionEnd()).blockNumber();
    QTextCursor edit(document());
    edit.beginEditBlock();
    for (int n = last; n >= first; --n) {
        QTextBlock b = document()->findBlockByNumber(n);
        if (b.text().startsWith("#>")) {
            QTextCursor r(b);
            r.select(QTextCursor::BlockUnderCursor);
            if (b.blockNumber() == 0) // no previous line break to take along
                r.select(QTextCursor::LineUnderCursor);
            r.removeSelectedText();
        }
    }
    edit.endEditBlock();
}

QTextCursor ScriptEdit::cellCursor(const QTextCursor &at, int *next) const
{
    QTextBlock first = at.block();
    // the first line of the cell: the line after the nearest marker at or above the cursor
    while (first.isValid() && !ScriptHighlighter::isCellMarker(first.text()))
        first = first.previous();
    first = first.isValid() ? first.next() : document()->begin();
    // the line after the last one: the next marker below
    QTextBlock end = first;
    while (end.isValid() && !ScriptHighlighter::isCellMarker(end.text()))
        end = end.next();
    if (next)
        *next = end.isValid() ? end.blockNumber() : -1;
    QTextBlock last = end.isValid() ? end.previous() : document()->lastBlock();
    QTextCursor c(document());
    if (!first.isValid() || last.blockNumber() < first.blockNumber()) {
        c.setPosition(first.isValid() ? first.position() : document()->characterCount() - 1);
        return c; // an empty cell
    }
    c.setPosition(first.position());
    c.setPosition(last.position() + last.length() - 1, QTextCursor::KeepAnchor);
    return c;
}

void ScriptEdit::executeCell()
{
    QTextCursor c = cellCursor(textCursor());
    clearCellOutput(c);
    c = cellCursor(textCursor());
    if (c.selectedText().trimmed().isEmpty())
        return;
    runCursor(c, true);
}

void ScriptEdit::executeCellAndAdvance()
{
    clearCellOutput(cellCursor(textCursor()));
    int next = -1;
    QTextCursor c = cellCursor(textCursor(), &next);
    // a cursor on the next marker follows the text that the run inserts above it
    QTextCursor marker(document());
    if (next >= 0)
        marker = QTextCursor(document()->findBlockByNumber(next));
    if (!c.selectedText().trimmed().isEmpty())
        runCursor(c, true);
    if (next >= 0) {
        QTextBlock b = marker.block();
        if (b.next().isValid())
            b = b.next();
        setTextCursor(QTextCursor(b));
        ensureCursorVisible();
    }
}

void ScriptEdit::sendToIPython()
{
    QString code = textCursor().selectedText();
    if (code.trimmed().isEmpty())
        code = cellCursor(textCursor()).selectedText();
    code.replace(QChar::ParagraphSeparator, "\n");
    if (!code.trimmed().isEmpty())
        emit ipythonRequested(code);
}

bool ScriptEdit::executeAll()
{
    QString fname = "<%1>";
    fname = fname.arg(objectName());
    myScript->setName(fname);
    myScript->setCode(toPlainText());
    printCursor.movePosition(QTextCursor::End, QTextCursor::MoveAnchor);
    printCursor.insertText("\n");
    const bool ok = myScript->exec();
    d_error = false; // or the next line that is right would be red
    return ok;
}

void ScriptEdit::evaluate()
{
    QString fname = "<%1:%2>";
    fname = fname.arg(objectName());
    QTextCursor codeCursor = textCursor();
    if (codeCursor.selectedText().isEmpty()) {
        codeCursor.movePosition(QTextCursor::StartOfLine, QTextCursor::MoveAnchor);
        codeCursor.movePosition(QTextCursor::EndOfLine, QTextCursor::KeepAnchor);
    }
    fname = fname.arg(lineNumber(codeCursor.selectionStart()));

    myScript->setName(fname);
    myScript->setCode(codeCursor.selectedText().replace(QChar::ParagraphSeparator, "\n"));
    printCursor.setPosition(codeCursor.selectionEnd(), QTextCursor::MoveAnchor);
    printCursor.movePosition(QTextCursor::EndOfLine, QTextCursor::MoveAnchor);
    printCursor.insertText("\n");
    QVariant res = myScript->eval();

    d_changing_fmt = true;
    if (d_error)
        codeCursor.mergeBlockFormat(d_fmt_failure);
    else
        codeCursor.mergeBlockFormat(d_fmt_success);

    if (res.isValid())
        if (!res.isNull() && res.canConvert(QVariant::String)) {
            QString strVal = res.toString();
            strVal.replace("\n", "\n#> ");
            printCursor.insertText("\n");
            printCursor.mergeBlockFormat(d_fmt_default);
            if (!strVal.isEmpty())
                printCursor.insertText("#> " + strVal + "\n");
        }

    d_changing_fmt = false;
    d_error = false;
    setTextCursor(printCursor);
}

void ScriptEdit::exportPDF(const QString &fileName)
{
    QTextDocument *doc = document();
    QPrinter printer;
    printer.setColorMode(QPrinter::GrayScale);
    printer.setCreator("SciDAVis");
    printer.setOutputFormat(QPrinter::PdfFormat);
    printer.setOutputFileName(fileName);
    doc->print(&printer);
}

void ScriptEdit::print()
{
    QTextDocument *doc = document();
    QPrinter printer;
    printer.setColorMode(QPrinter::GrayScale);
    if (choosePrinter(printer, this))
        doc->print(&printer);
}

QString ScriptEdit::importASCII(const QString &filename)
{
    QString filter = tr("Text") + " (*.txt *.TXT);;";
    filter += scriptEnv->fileFilter();
    filter += tr("All Files") + " (*)";

    QString f;
    if (filename.isEmpty())
        f = QFileDialog::getOpenFileName(this, tr("Import Text From File"), QString(), filter, 0);
    else
        f = filename;
    if (f.isEmpty())
        return QString();
    QFile file(f);
    if (!file.open(QIODevice::ReadOnly)) {
        QMessageBox::critical(this, tr("Error Opening File"),
                              tr("Could not open file \"%1\" for reading.").arg(f));
        return QString();
    }
    QTextStream s(&file);
    s.setEncoding(QStringConverter::Utf8);
    QString text = s.readAll(); // in one step, for Undo
    text.replace("\r\n", "\n");
    if (!text.isEmpty() && !text.endsWith('\n'))
        text += '\n';
    insertPlainText(text);
    file.close();
    return f;
}

QString ScriptEdit::exportASCII(const QString &filename)
{
    QString filter = tr("Text") + " (*.txt *.TXT);;";
    filter += scriptEnv->fileFilter();
    filter += tr("All Files") + " (*)";

    QString selectedFilter;
    QString fn;
    if (filename.isEmpty())
        fn = QFileDialog::getSaveFileName(this, tr("Save Text to File"), QString(), filter,
                                          &selectedFilter, QFileDialog::DontResolveSymlinks);
    else
        fn = filename;

    if (!fn.isEmpty()) {
        QFileInfo fi(fn);
        QString baseName = fi.fileName();
        if (!baseName.contains(".")) {
            if (selectedFilter.contains(".txt"))
                fn.append(".txt");
            else if (selectedFilter.contains(".py"))
                fn.append(".py");
        }

        QFile f(fn);
        if (!f.open(QIODevice::WriteOnly)) {
            QMessageBox::critical(0, tr("File Save Error"),
                                  tr("Could not write to file: <br><h4> %1 </h4><p>Please verify "
                                     "that you have the right to write to this location!")
                                          .arg(fn));
            return QString();
        }

        QTextStream t(&f);
        t.setEncoding(QStringConverter::Utf8);
        t << toPlainText();
        f.close();
    }
    return fn;
}

void ScriptEdit::changeEvent(QEvent *e)
{
    QTextEdit::changeEvent(e);
    if (e->type() == QEvent::PaletteChange || e->type() == QEvent::ApplicationPaletteChange) {
        const bool dark = palette().color(QPalette::Base).lightness() < 128;
        d_fmt_success.setBackground(QBrush(dark ? QColor(36, 92, 48) : QColor(128, 255, 128)));
        d_fmt_failure.setBackground(QBrush(dark ? QColor(120, 42, 42) : QColor(255, 128, 128)));
        if (d_highlighter)
            d_highlighter->refreshTheme();
    }
}

void ScriptEdit::updateIndentation()
{
    QTextCursor cursor = textCursor();
    QTextBlock para = cursor.block();
    QString prev = para.previous().text();
    int i;
    for (i = 0; i < prev.size() && prev[i].isSpace(); i++)
        ;
    QString indent = prev.mid(0, i);
    cursor.movePosition(QTextCursor::StartOfLine, QTextCursor::MoveAnchor);
    cursor.insertText(indent);
}
