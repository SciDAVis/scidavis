/***************************************************************************
    File                 : MyWidget.cpp
    Project              : SciDAVis
    Description          : MDI window widget
    --------------------------------------------------------------------
    Copyright            : (C) 2006-2009 Knut Franke (knut.franke*gmx.de)
    Copyright            : (C) 2006-2009 Tilman Benkert (thzs*gmx.net)
    Copyright            : (C) 2006-2007 by Ion Vasilief (ion_vasilief*yahoo.fr)
                           (replace * with @ in the email address)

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
#include <QFileInfo>
#include "MyWidget.h"
#include "Folder.h"

#include <QAction>
#include <QKeySequence>
#include <QMenu>
#include <QMessageBox>
#include <QEvent>
#include <QCloseEvent>
#include <QString>
#include <QLocale>
#include <QIcon>
#include <QtDebug>

MyWidget::MyWidget(const QString &label, QWidget *parent, const QString name, Qt::WindowFlags f)
    : QMdiSubWindow(parent, f)
{
    w_label = label;
    caption_policy = Both;
    askOnClose = true;
    w_status = Normal;
    setObjectName(QString(name));

    // Qt gives Ctrl+W to "Close" in the menu of the title too. Two owners of a key: neither gets it.
    // The key belongs to the command "Close Window" of the program, Ctrl+F4 stays here.
    const QKeySequence ctrlW(Qt::CTRL | Qt::Key_W);
    if (QMenu *menu = systemMenu())
        for (QAction *a : menu->actions()) {
            QList<QKeySequence> keys = a->shortcuts();
            if (keys.removeAll(ctrlW))
                a->setShortcuts(keys);
        }
}

// a window label is often a file path: tabs and captions show just the file name
static QString shortLabel(const QString &label)
{
    if (label.contains('/') || label.contains('\\'))
        return QFileInfo(label).fileName();
    return label;
}

void MyWidget::updateCaption()
{
    const QString lbl = shortLabel(windowLabel());
    switch (caption_policy) {
    case Name:
        setWindowTitle(name());
        break;

    case Label:
        if (!lbl.isEmpty())
            setWindowTitle(lbl);
        else
            setWindowTitle(name());
        break;

    case Both:
        if (!lbl.isEmpty() && lbl != name())
            setWindowTitle(name() + " - " + lbl);
        else
            setWindowTitle(name());
        break;
    }
    // the main window title shows the folder of the active file
    if (QWidget *top = window()) {
        const QString full = windowLabel();
        if (full.contains('/') || full.contains('\\'))
            top->setProperty("lastFileDir", QFileInfo(full).absolutePath());
        QMetaObject::invokeMethod(top, "updateMainTitle", Qt::QueuedConnection);
    }
}

void MyWidget::closeEvent(QCloseEvent *e)
{
    if (askOnClose) {
        switch (QMessageBox::information(this, tr("SciDAVis"),
                                         tr("Do you want to hide or delete") + "<p><b>'"
                                                 + objectName() + "'</b> ?",
                                         tr("Delete"), tr("Hide"), tr("Cancel"), 0, 2)) {
        case 0:
            emit closedWindow(this);
            e->accept();
            break;

        case 1:
            e->ignore();
            emit hiddenWindow(this);
            break;

        default: // the question was closed in another way: the window stays, or it would be deleted
            e->ignore(); // while the project still knows it
            break;
        }
    } else {
        emit closedWindow(this);
        e->accept();
    }
}

QString MyWidget::aspect()
{
    QString s = tr("Normal");
    switch (w_status) {
    case Hidden:
        return tr("Hidden");
        break;

    case Normal:
        break;

    case Minimized:
        return tr("Minimized");
        break;

    case Maximized:
        return tr("Maximized");
        break;
    }
    return s;
}

// The tab bar of QMdiArea has no way to hide a tab, and it re-activates (and so re-shows) other
// hidden windows when the current one goes away. So a window hidden on purpose leaves the area
// in tabbed mode (which removes its tab) and joins it again when it is shown. QMdiArea hides
// windows by itself too, so this cannot be done in setVisible().
void MyWidget::hideInTabs()
{
    QMdiArea *area = mdiArea();
    if (area && area->viewMode() == QMdiArea::TabbedView && !d_leaving) {
        d_leaving = true; // removeSubWindow() hides the window once more
        d_hiddenFrom = area;
        QMdiSubWindow::hide();
        area->removeSubWindow(this);
        d_leaving = false;
    } else
        hide();
}

void MyWidget::putAway()
{
    setParent(nullptr);
    overrideWindowState(Qt::WindowNoState);
}

void MyWidget::setVisible(bool visible)
{
    if (visible && d_hiddenFrom && !mdiArea()) {
        QMdiArea *area = d_hiddenFrom;
        d_hiddenFrom = nullptr;
        // The flag stays from the time before, but QMdiSubWindow is not in its maximized mode any more:
        // showMaximized() would do nothing, and the next resize would leave a floating frame.
        // Without an event: that one would show the window at once.
        overrideWindowState(windowState() & ~Qt::WindowMaximized);
        area->addSubWindow(this);
    }
    QMdiSubWindow::setVisible(visible);
}

void MyWidget::changeEvent(QEvent *event)
{
    if (!isHidden() && event->type() == QEvent::WindowStateChange) {
        if (((QWindowStateChangeEvent *)event)->oldState() == windowState())
            return;
        if (windowState() & Qt::WindowMinimized)
            w_status = Minimized;
        else if (windowState() & Qt::WindowMaximized)
            w_status = Maximized;
        else
            w_status = Normal;
        emit statusChanged(this);
    }
    QMdiSubWindow::changeEvent(event);
}

void MyWidget::contextMenuEvent(QContextMenuEvent *e)
{
    if (!this->widget()->geometry().contains(e->pos())) {
        emit showTitleBarMenu();
        e->accept();
    }
}

void MyWidget::setStatus(Status s)
{
    if (w_status == s)
        return;

    w_status = s;
    emit statusChanged(this);
}

void MyWidget::setHidden()
{
    w_status = Hidden;
    emit statusChanged(this);
    hideInTabs();
}

void MyWidget::setNormal()
{
    showNormal();
    w_status = Normal;
    emit statusChanged(this);
}

void MyWidget::setMinimized()
{
    showMinimized();
    w_status = Minimized;
    emit statusChanged(this);
}

void MyWidget::setMaximized()
{
    if (isMinimized())
        showNormal(); // Qt gives a minimized window only its normal size at the first showMaximized()
    showMaximized();
    w_status = Maximized;
    emit statusChanged(this);
}
