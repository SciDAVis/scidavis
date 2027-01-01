/***************************************************************************
    File                 : Folder.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief,
                           Tilman Benkert,
                                          Knut Franke
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net,
                           knut.franke*gmx.de
    Description          : Folder for the project explorer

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
#include "ApplicationWindow.h"
#include "SvgIcon.h"
#include "Folder.h"

#include <qobject.h>
#include <qdatetime.h>
#include <qpixmap.h>

#include <qevent.h>
#include <qpoint.h>
#include <qmessagebox.h>
#include <qstringlist.h>
#include <qapplication.h>
#include <qcursor.h>
// Added by qt3to4:
#include <QKeyEvent>
#include <QDropEvent>
#include <QMouseEvent>
#include <QDrag>
#include <QHeaderView>

Folder::Folder(const QString &name) : d_active_window(0), myFolderListItem(nullptr)
{
    QObject::setObjectName(name);
    birthdate = ApplicationWindow::localizedDateTime(QDateTime::currentDateTime());

    // FIXME: This doesn't work anymore in Qt4, need alternative method
    // lstWindows.setAutoDelete( true );
}

QList<Folder *> Folder::folders() const
{
    QList<Folder *> lst;
    foreach (QObject *f, children())
        lst.append((Folder *)f);
    return lst;
}

QStringList Folder::subfolders()
{
    QStringList list = QStringList();
    QObjectList folderList = children();
    if (!folderList.isEmpty()) {
        QObject *f;
        foreach (f, folderList)
            list << static_cast<Folder *>(f)->name();
    }
    return list;
}

QString Folder::path()
{
    QString s = "/" + QString(name()) + "/";
    Folder *parentFolder = (Folder *)parent();
    while (parentFolder) {
        s.prepend("/" + QString(parentFolder->name()));
        parentFolder = (Folder *)parentFolder->parent();
    }
    return s;
}

Folder *Folder::findSubfolder(const QString &s, bool caseSensitive, bool partialMatch)
{
    QObjectList folderList = children();
    if (!folderList.isEmpty()) {
        QObject *f;

        foreach (f, folderList) {
            QString name = static_cast<Folder *>(f)->name();
            if (partialMatch) {
                if (caseSensitive && name.startsWith(s, Qt::CaseSensitive))
                    return static_cast<Folder *>(f);
                else if (!caseSensitive && name.startsWith(s, Qt::CaseInsensitive))
                    return static_cast<Folder *>(f);
            } else // partialMatch == false
            {
                if (caseSensitive && name == s)
                    return static_cast<Folder *>(f);
                else if (!caseSensitive && (name.toLower() == s.toLower()))
                    return static_cast<Folder *>(f);
            }
        }
    }
    return 0;
}

MyWidget *Folder::findWindow(const QString &s, bool windowNames, bool labels, bool caseSensitive,
                             bool partialMatch)
{
    Qt::CaseSensitivity cs = Qt::CaseSensitive;
    if (!caseSensitive)
        cs = Qt::CaseInsensitive;
    MyWidget *w;
    foreach (w, lstWindows) {
        if (windowNames) {
            QString name = w->name();
            if (partialMatch && name.startsWith(s, cs))
                return w;
            else if (name.compare(s, cs) == 0)
                return w;
        }

        if (labels) {
            QString label = w->windowLabel();
            if (partialMatch && label.startsWith(s, cs))
                return w;
            else if (label.compare(s, cs) == 0)
                return w;
        }
    }
    return 0;
}

MyWidget *Folder::window(const QString &name, const char *cls, bool recursive)
{
    foreach (MyWidget *w, lstWindows)
        if (w->inherits(cls) && name == w->name().mid(0, w->name().indexOf("@")))
            return w;
    if (!recursive)
        return NULL;
    foreach (QObject *f, children()) {
        MyWidget *w = ((Folder *)f)->window(name, cls, true);
        if (w)
            return w;
    }
    return NULL;
}

Folder *Folder::rootFolder()
{
    Folder *i = this;
    while (i->parent())
        i = (Folder *)i->parent();
    return i;
}

/*****************************************************************************
 *
 * Class FolderListItem
 *
 *****************************************************************************/

FolderListItem::FolderListItem(QTreeWidget *parent, Folder *f)
    : QTreeWidgetItem(parent, FolderListItem::FolderType)
{
    myFolder = f;

    setText(0, f->name());
    setExpanded(true);
    setActive(true);
    setFlags(flags() | Qt::ItemIsDragEnabled | Qt::ItemIsDropEnabled);
}

FolderListItem::FolderListItem(FolderListItem *parent, Folder *f)
    : QTreeWidgetItem(parent, FolderListItem::FolderType)
{
    myFolder = f;

    setText(0, f->name());
    setExpanded(true);
    setActive(true);
}

void FolderListItem::setActive(bool o)
{
    if (o)
        setIcon(0, themeIcon("folder_open", ":/folder_open.xpm"));
    else
        setIcon(0, themeIcon("folder_closed", ":/folder_closed.xpm"));

    setSelected(o);
}

bool FolderListItem::isChildOf(FolderListItem *src)
{
    FolderListItem *parent = (FolderListItem *)this->parent();
    while (parent) {
        if (parent == src)
            return true;

        parent = (FolderListItem *)parent->parent();
    }
    return false;
}

int FolderListItem::depth()
{
    int c = 0;
    FolderListItem *parent = (FolderListItem *)this->parent();
    while (parent) {
        c++;
        parent = (FolderListItem *)parent->parent();
    }
    return c;
}

void FolderListItem::setData(int column, int role, const QVariant &value)
{
    if ((role == Qt::EditRole) && (column == 0)
        && (value
            != this->text(
                    0))) { // data should be accepted or rejected on slot connected to this signal
        emit this->folderListView()->itemRenamed(this, column, value.toString());
    } else {
        QTreeWidgetItem::setData(column, role, value);
    }
}
/*****************************************************************************
 *
 * Class FolderListView
 *
 *****************************************************************************/

FolderListView::FolderListView(const QString &name) : mousePressed(false)
{
    setObjectName(name.toLocal8Bit());
    setAcceptDrops(true);
    viewport()->setAcceptDrops(true);
    setDropIndicatorShown(true);
    setDragDropOverwriteMode(true); // things are dropped on a folder, not between the lines
}

void FolderListView::startDrag(Qt::DropActions supportedActions)
{
    QTreeWidgetItem *item = currentItem();
    if (!item)
        return;

    if (item == topLevelItem(0) && item->treeWidget()->rootIsDecorated())
        return; // it's the project folder so we don't want the user to move it

    QPixmap pix;
    if (item->type() == FolderListItem::FolderType)
        pix = themeIcon("folder_closed", ":/folder_closed.xpm").pixmap(QSize(24, 24));
    else
        pix = item->icon(0).pixmap(QSize(24, 24));

    QDrag *drag = new QDrag(viewport());
    drag->setPixmap(pix);
    drag->setHotSpot(QPoint(pix.width() / 2, pix.height() / 2));

    QList<QTreeWidgetItem *> lst;
    QTreeWidgetItemIterator it(this);
    while (*it) {
        if ((*it)->isSelected())
            lst.append(*it);
        it++;
    }

    emit dragItems(lst);
    drag->setMimeData(mimeData(lst));
    drag->exec(supportedActions);
}

void FolderListView::dragMoveEvent(QDragMoveEvent *e)
{
    QTreeWidget::dragMoveEvent(e); // scrolls, shows the place
    QTreeWidgetItem *dest = itemAt(e->position().toPoint());
    if (dest && dest->type() == FolderListItem::FolderType)
        e->accept();
    else
        e->ignore(); // the mouse pointer tells that nothing can be dropped here
}

void FolderListView::dropEvent(QDropEvent *e)
{
    QTreeWidgetItem *dest = itemAt(e->pos());
    if (dest && dest->type() == FolderListItem::FolderType) {
        e->accept();
        this->setState(QAbstractItemView::NoState); // hack to clear DraggingState
        emit dropItems(dest);
        mousePressed = false;
    } else
        e->ignore();
}

void FolderListView::keyPressEvent(QKeyEvent *e)
{
    if (isRenaming()) {
        e->ignore();
        return;
    }
    QTreeWidgetItem *item = currentItem();
    if (!item) {
        if (e->key() == Qt::Key_Backspace) // an empty folder
            emit goUp();
        else
            QTreeWidget::keyPressEvent(e);
        return;
    }

    if (e->key() == Qt::Key_Backspace) {
        emit goUp();
        e->accept();
    } else if (item->type() >= QTreeWidgetItem::UserType
        && (e->key() == Qt::Key_Enter || e->key() == Qt::Key_Return)) {
        emit itemDoubleClicked(item, 0);
        e->accept();
    } else if (e->key() == Qt::Key_F2) {
        if (item)
            emit renameItem(item, 0);
        e->accept();
    } else if (e->key() == Qt::Key_A && e->modifiers() == Qt::ControlModifier) {
        selectAll();
        e->accept();
    } else if (e->key() == Qt::Key_F7) {
        emit addFolderItem();
        e->accept();
    } else if (e->key() == Qt::Key_F8 || (e->key() == Qt::Key_Delete && !e->isAutoRepeat())) {
        // Del comes here when "Delete Selection" is off: no window is active (all are hidden)
        emit deleteSelection();
        e->accept();
    } else
        QTreeWidget::keyPressEvent(e);
}

void FolderListView::mouseDoubleClickEvent(QMouseEvent *e)
{
    if (isRenaming()) {
        e->ignore();
        return;
    }

    if (d_ignoreDouble) {
        d_ignoreDouble = false;
        e->accept();
        return;
    }

    QTreeWidget::mouseDoubleClickEvent(e);
}

void FolderListView::mousePressEvent(QMouseEvent *e)
{
    d_ignoreDouble = false;
    QTreeWidget::mousePressEvent(e);
    if (e->button() == Qt::LeftButton) {
        presspos = e->pos();
        mousePressed = true;
    }
}

void FolderListView::mouseReleaseEvent(QMouseEvent *e)
{
    QTreeWidget::mouseReleaseEvent(e); // a click on one of several chosen lines chooses this one
    const bool click = mousePressed && e->button() == Qt::LeftButton;
    mousePressed = false;
    if (!click)
        return;
    QTreeWidgetItem *item = itemAt(e->pos());
    if (item && item == itemAt(presspos))
        emit itemReleased(item);
}

void FolderListView::mouseMoveEvent(QMouseEvent *e)
{
    if (mousePressed
        && (presspos - e->pos()).manhattanLength() > QApplication::startDragDistance()) {
        mousePressed = false;
        QTreeWidgetItem *item = itemAt(presspos);
        if (item)
            startDrag();
    }
}

void FolderListView::updateGeometries()
{
    QTreeWidget::updateGeometries();
    if (columnCount() != 1)
        return;
    // The tree of folders. Its only column fills the width (a click beside a short name counts too), but a
    // name that is longer has its full width, and a scroll bar: a stretched column would cut it.
    const bool fits = sizeHintForColumn(0) <= viewport()->width();
    if (header()->stretchLastSection() != fits) {
        header()->setStretchLastSection(fits);
        header()->setSectionResizeMode(QHeaderView::ResizeToContents); // measures at once
    }
}

void FolderListView::adjustColumns()
{
    for (int i = 0; i < columnCount(); i++)
        resizeColumnToContents(i);
}

/*****************************************************************************
 *
 * Class WindowListItem
 *
 *****************************************************************************/

WindowListItem::WindowListItem(QTreeWidget *parent, MyWidget *w)
    : QTreeWidgetItem(parent, WindowListItem::WindowType)
{
    myWindow = w;
    this->treeWidget()->setCurrentItem(
            this, 0, QItemSelectionModel::ClearAndSelect | QItemSelectionModel::Rows);

    setFlags((flags() | Qt::ItemIsDragEnabled) & ~Qt::ItemIsDropEnabled);
}

void WindowListItem::setData(int column, int role, const QVariant &value)
{
    if (role
        == Qt::EditRole) { // data should be accepted or rejected on slot connected to this signal
        if (column == 0)
            emit this->folderListView()->itemRenamed(this, column, value.toString());
    } else {
        QTreeWidgetItem::setData(column, role, value);
    }
}
