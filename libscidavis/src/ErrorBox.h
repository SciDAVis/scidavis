#ifndef ERRORBOX_H
#define ERRORBOX_H

#include <QApplication>
#include <QCursor>
#include <QDebug>
#include <QList>
#include <QMessageBox>

//! Lifts the busy (hourglass) cursors while a modal box is open and puts them back afterwards.
//! Calculations set a wait cursor and report a formula error from inside: without this the
//! hourglass stays over the box until the user has pressed OK.
class ArrowCursorScope
{
public:
    ArrowCursorScope()
    {
        while (const QCursor *c = QApplication::overrideCursor()) {
            d_saved.prepend(*c);
            QApplication::restoreOverrideCursor();
        }
    }
    ~ArrowCursorScope()
    {
        for (const QCursor &c : std::as_const(d_saved))
            QApplication::setOverrideCursor(c);
    }
    ArrowCursorScope(const ArrowCursorScope &) = delete;
    ArrowCursorScope &operator=(const ArrowCursorScope &) = delete;

private:
    QList<QCursor> d_saved;
};

//! Error of a calculation (fit, matrix inversion...): a message box for the user, but while a script
//! runs in batch mode (-x) the text goes to stderr: a modal box would hang the script, with nobody
//! to press OK.
inline void showCalcError(QWidget *parent, const QString &title, const QString &text)
{
    if (qApp->property("scidavisBatch").toBool()) {
        qWarning().noquote() << title + ": " + text;
        return;
    }
    ArrowCursorScope arrow;
    QMessageBox::critical(parent, title, text);
}

#endif
