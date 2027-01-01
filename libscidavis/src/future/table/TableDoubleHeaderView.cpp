/***************************************************************************
    File                 : TableDoubleHeaderView.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2007 by Tilman Benkert,
    Email (use @ for *)  : thzs*gmx.net
    Description          : Horizontal header for TableView displaying comments in a second header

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

#include "TableDoubleHeaderView.h"
#include "TableCommentsHeaderModel.h"
#include <QApplication>
#include <QEvent>
#include <QLayout>
#include <QPainter>
#include <QRegularExpression>
#include <QStyleOptionHeader>

TableCommentsHeaderView::TableCommentsHeaderView(QWidget *parent)
    : QHeaderView(Qt::Horizontal, parent)
{
}

TableCommentsHeaderView::~TableCommentsHeaderView()
{
    delete model();
}

void TableCommentsHeaderView::setModel(QAbstractItemModel *model)
{
    Q_ASSERT(model->inherits("TableModel"));
    QAbstractItemModel *old_model = QHeaderView::model();
    TableCommentsHeaderModel *new_model =
            new TableCommentsHeaderModel(static_cast<TableModel *>(model));
    QHeaderView::setModel(new_model);
    QObject::disconnect(
            new_model, SIGNAL(columnsInserted(QModelIndex, int, int)), this,
            SLOT(sectionsInserted(
                    QModelIndex, int,
                    int))); // We have to make sure sectionsInserted is called in the right order
    delete old_model;
}

TableDoubleHeaderView::TableDoubleHeaderView(QWidget *parent) : QHeaderView(Qt::Horizontal, parent)
{
    setDefaultAlignment(Qt::AlignLeft | Qt::AlignTop);
    d_slave = new TableCommentsHeaderView(this);
    d_slave->setDefaultAlignment(Qt::AlignLeft | Qt::AlignTop);
    d_slave->hide(); // painted directly by TableDoubleHeaderView::paintSection
    d_show_comments = true;
}

TableDoubleHeaderView::~TableDoubleHeaderView()
{
    delete d_slave;
}

QSize TableDoubleHeaderView::sizeHint() const
{
    QSize master_size, slave_size;
    master_size = QHeaderView::sizeHint();
    slave_size = d_slave->sizeHint();
    if (d_show_comments)
        master_size.setHeight(master_size.height() + slave_size.height());
    return master_size;
}

void TableDoubleHeaderView::setModel(QAbstractItemModel *model)
{
    Q_ASSERT(model->inherits("TableModel"));
    d_slave->setModel(model);
    QHeaderView::setModel(model);
    connect(model, SIGNAL(headerDataChanged(Qt::Orientation, int, int)), this,
            SLOT(headerDataChanged(Qt::Orientation, int, int)));
}

void TableDoubleHeaderView::paintSection(QPainter *painter, const QRect &rect,
                                         int logicalIndex) const
{
    QRect master_rect = rect;
    if (d_show_comments)
        master_rect = rect.adjusted(0, 0, 0, -d_slave->sizeHint().height());
    // "name[X]" is drawn as the name with a coloured tag for the role (X, Y, Z, error) on the right,
    // like the column header of Origin; the comment (long name) sits in the second line
    static const QRegularExpression tagged(QStringLiteral("^(.*)\\[(X|Y|Z|xEr|yEr)(\\d*)\\]$"),
                                           QRegularExpression::DotMatchesEverythingOption);
    const QString shown = model()->headerData(logicalIndex, Qt::Horizontal, Qt::DisplayRole).toString();
    const QRegularExpressionMatch m = tagged.match(shown);
    if (!m.hasMatch()) {
        QHeaderView::paintSection(painter, master_rect, logicalIndex);
    } else {
        const QString tag = m.captured(2) + m.captured(3);
        QStyleOptionHeader opt;
        initStyleOptionForIndex(&opt, logicalIndex);
        opt.rect = master_rect;
        opt.text = m.captured(1);
        style()->drawControl(QStyle::CE_HeaderSection, &opt, painter, this);

        QFont f = painter->font();
        f.setBold(true);
        const QFontMetrics fm(f);
        const int tw = fm.horizontalAdvance(tag) + 8;

        QStyleOptionHeader label = opt;
        if (master_rect.width() > tw + 8)
            label.rect = master_rect.adjusted(6, 0, -(tw + 2), 0); // 6: clear of the stripe
        else
            label.rect = master_rect.adjusted(4, 0, -2, 0);
        style()->drawControl(QStyle::CE_HeaderLabel, &label, painter, this);

        const bool dark = palette().color(QPalette::Window).lightness() < 128;
        QColor c;
        if (m.captured(2) == "X")
            c = dark ? QColor(100, 170, 255) : QColor(46, 117, 204);
        else if (m.captured(2) == "Y")
            c = dark ? QColor(235, 115, 80) : QColor(201, 82, 48);
        else if (m.captured(2) == "Z")
            c = dark ? QColor(78, 196, 130) : QColor(46, 150, 90);
        else
            c = dark ? QColor(225, 180, 65) : QColor(176, 132, 20); // errors
        // the role: a coloured stripe on the left edge of the column and the letter on the right
        // (a filled box with an "X" looked like a close button)
        painter->save();
        painter->setPen(Qt::NoPen);
        painter->setBrush(c);
        painter->drawRect(QRect(master_rect.left(), master_rect.top() + 2, 3, master_rect.height() - 4));
        painter->setFont(f);
        painter->setPen(c);
        painter->drawText(QRect(master_rect.right() - tw, master_rect.top(), tw - 2, master_rect.height()),
                          Qt::AlignRight | Qt::AlignVCenter, tag);
        painter->restore();
    }
    if (d_show_comments && rect.height() > QHeaderView::sizeHint().height()) {
        QRect slave_rect = rect.adjusted(0, QHeaderView::sizeHint().height(), 0, 0);
        d_slave->paintSection(painter, slave_rect, logicalIndex);
    }
}

bool TableDoubleHeaderView::areCommentsShown() const
{
    return d_show_comments;
}

void TableDoubleHeaderView::showComments(bool on)
{
    d_show_comments = on;
    refresh();
}

void TableDoubleHeaderView::refresh()
{
    // adjust geometry and repaint header (still looking for a more elegant solution)
    d_slave->setStretchLastSection(true); // ugly hack (flaw in Qt? Does anyone know a better way?)
    d_slave->updateGeometry();
    d_slave->setStretchLastSection(false); // ugly hack part 2
    setStretchLastSection(true); // ugly hack (flaw in Qt? Does anyone know a better way?)
    updateGeometry();
    setStretchLastSection(false); // ugly hack part 2
    update();
}

void TableDoubleHeaderView::headerDataChanged(Qt::Orientation orientation, int logicalFirst,
                                              int logicalLast)
{
    Q_UNUSED(logicalFirst);
    Q_UNUSED(logicalLast);
    if (orientation == Qt::Horizontal)
        refresh();
}

void TableDoubleHeaderView::sectionsInserted(const QModelIndex &parent, int logicalFirst,
                                             int logicalLast)
{
    d_slave->sectionsInserted(parent, logicalFirst, logicalLast);
    QHeaderView::sectionsInserted(parent, logicalFirst, logicalLast);
    Q_ASSERT(d_slave->count() == QHeaderView::count());
}
