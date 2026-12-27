/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "CommandPalette.h"

#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMenu>
#include <QMenuBar>
#include <QPainter>
#include <QStyledItemDelegate>
#include <QVBoxLayout>

#include <algorithm>

static QString plain(QString s)
{
    s.replace("&&", "\x01");
    s.remove('&');
    return s.replace("\x01", "&").section('\t', 0, 0);
}

namespace {
enum Role { EntryRole = Qt::UserRole, NameRole, MenuRole, KeyRole, LastRecentRole };
const int kRow = 28, kRows = 12, kWidth = 620, kShadow = 12, kPad = 8;

QColor mix(const QColor &a, const QColor &b, qreal part)
{
    return QColor::fromRgbF(a.redF() + (b.redF() - a.redF()) * part, a.greenF() + (b.greenF() - a.greenF()) * part,
                            a.blueF() + (b.blueF() - a.blueF()) * part);
}

//! "Name  menu path                [Ctrl] + [T]"
class CommandDelegate : public QStyledItemDelegate
{
public:
    using QStyledItemDelegate::QStyledItemDelegate;
    QSize sizeHint(const QStyleOptionViewItem &, const QModelIndex &) const override { return QSize(0, kRow); }

    void paint(QPainter *p, const QStyleOptionViewItem &o, const QModelIndex &i) const override
    {
        const QColor base = o.palette.color(QPalette::Base), text = o.palette.color(QPalette::Text);
        const QColor grey = mix(base, text, 0.6);
        p->save();
        p->setRenderHint(QPainter::Antialiasing);
        if (o.state & (QStyle::State_Selected | QStyle::State_MouseOver)) {
            p->setPen(Qt::NoPen);
            p->setBrush(mix(base, o.palette.color(QPalette::Highlight), o.state & QStyle::State_Selected ? 0.28 : 0.1));
            p->drawRoundedRect(QRectF(o.rect).adjusted(0, 1, 0, -1), 4, 4);
        }
        QRect r = o.rect.adjusted(8, 0, -8, 0);
        qvariant_cast<QIcon>(i.data(Qt::DecorationRole)).paint(p, QRect(r.left(), r.center().y() - 7, 16, 16));
        r.setLeft(r.left() + 24);

        QFont small = o.font;
        if (small.pointSizeF() > 0)
            small.setPointSizeF(small.pointSizeF() * 0.9);
        const QFontMetrics fs(small), fm(o.font);
        // the keys, from right to left
        p->setFont(small);
        const QStringList chords = i.data(KeyRole).toString().split(", ", Qt::SkipEmptyParts);
        for (int c = chords.size() - 1; c >= 0; --c) {
            QString chord = chords[c];
            const bool plus = chord.endsWith('+'); // the key "+" itself
            if (plus)
                chord.chop(1);
            QStringList keys = chord.split('+', Qt::SkipEmptyParts);
            if (plus)
                keys << "+";
            for (int k = keys.size() - 1; k >= 0; --k) {
                const int w = qMax(18, fs.horizontalAdvance(keys[k]) + 10), h = fs.height() + 4;
                const QRectF cap(r.right() - w + 0.5, r.center().y() - h / 2 + 0.5, w, h);
                p->setPen(mix(base, text, 0.25));
                p->setBrush(mix(base, text, 0.07));
                p->drawRoundedRect(cap, 3, 3);
                p->setPen(text);
                p->drawText(cap, Qt::AlignCenter, keys[k]);
                r.setRight(r.right() - w - 2);
                if (k > 0) {
                    p->setPen(grey);
                    p->drawText(QRect(r.right() - 9, r.top(), 9, r.height()), Qt::AlignCenter, "+");
                    r.setRight(r.right() - 11);
                }
            }
            r.setRight(r.right() - 8);
        }
        p->setFont(o.font);
        p->setPen(text);
        const QString name = fm.elidedText(i.data(NameRole).toString(), Qt::ElideRight, r.width());
        p->drawText(r, Qt::AlignLeft | Qt::AlignVCenter, name);
        r.setLeft(r.left() + fm.horizontalAdvance(name) + 10);
        if (r.width() > 40) {
            p->setFont(small);
            p->setPen(grey);
            p->drawText(r, Qt::AlignLeft | Qt::AlignVCenter, fs.elidedText(i.data(MenuRole).toString(), Qt::ElideRight, r.width()));
        }
        if (i.data(LastRecentRole).toBool()) {
            p->setPen(mix(base, text, 0.2));
            p->drawLine(o.rect.bottomLeft(), o.rect.bottomRight());
        }
        p->restore();
    }
};
} // namespace

CommandPalette::CommandPalette(QMenuBar *bar, const QStringList &recent, QWidget *parent)
    : QDialog(parent, Qt::Popup | Qt::FramelessWindowHint | Qt::NoDropShadowWindowHint), d_recent(recent)
{
    setAttribute(Qt::WA_TranslucentBackground); // rounded corners and the shadow are drawn in paintEvent()
    setObjectName("CommandPalette");
    setWindowTitle(tr("Find a command"));
    d_edit = new QLineEdit(this);
    d_edit->setPlaceholderText(tr("Type a part of the name of a command"));
    d_edit->setClearButtonEnabled(true);
    d_list = new QListWidget(this);
    d_list->setUniformItemSizes(true);
    d_list->setFrameShape(QFrame::NoFrame);
    d_list->setMouseTracking(true);
    d_list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    d_list->setItemDelegate(new CommandDelegate(d_list));
    d_list->setFocusPolicy(Qt::NoFocus);
    d_edit->setMinimumHeight(28);
    d_empty = new QLabel(tr("No such command"), this);
    d_empty->setAlignment(Qt::AlignCenter);
    d_empty->setFixedHeight(kRow);
    auto *l = new QVBoxLayout(this);
    l->setContentsMargins(kShadow + kPad, kShadow + kPad, kShadow + kPad, kShadow + kPad);
    l->setSpacing(6);
    l->addWidget(d_edit);
    l->addWidget(d_list);
    l->addWidget(d_empty);
    collect(bar, QString(), 0);
    d_edit->installEventFilter(this);
    connect(d_edit, &QLineEdit::textChanged, this, &CommandPalette::filter);
    connect(d_edit, &QLineEdit::returnPressed, this, &CommandPalette::accept);
    connect(d_list, &QListWidget::itemActivated, this, &CommandPalette::accept);
    connect(d_list, &QListWidget::itemClicked, this, &CommandPalette::accept);
    filter(QString());
    if (parent) { // under the menu, in the middle of the main window
        const QPoint top = bar->mapToGlobal(QPoint(0, bar->height()));
        move(parent->mapToGlobal(QPoint((parent->width() - width()) / 2, 0)).x(), top.y() - kShadow + 4);
    }
    d_edit->setFocus();
}

void CommandPalette::fitHeight()
{
    const int n = d_list->count();
    d_list->setVisible(n > 0);
    d_empty->setVisible(n == 0);
    d_list->setFixedHeight(qMin(n, kRows) * kRow);
    const int w = parentWidget() ? qBound(320, parentWidget()->width() - 40, kWidth) : kWidth;
    layout()->activate();
    setFixedSize(w + 2 * kShadow, 2 * (kShadow + kPad) + d_edit->minimumHeight() + layout()->spacing()
                                          + (n ? d_list->height() : kRow));
}

void CommandPalette::paintEvent(QPaintEvent *)
{
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    const QRectF box = QRectF(rect()).adjusted(kShadow, kShadow, -kShadow, -kShadow);
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(0, 0, 0, 9));
    for (int i = 1; i < kShadow; ++i)
        p.drawRoundedRect(box.adjusted(-i, -i + 2, i, i), 8 + i, 8 + i);
    const QColor base = palette().color(QPalette::Base);
    p.setPen(mix(base, palette().color(QPalette::Text), 0.25));
    p.setBrush(base);
    p.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8);
}

void CommandPalette::collect(QWidget *menu, const QString &path, int depth)
{
    if (depth > 6)
        return;
    const auto actions = menu->actions();
    for (QAction *a : actions) {
        if (a->isSeparator() || a->text().isEmpty() || !a->isVisible())
            continue;
        const QString full = path.isEmpty() ? plain(a->text()) : path + " > " + plain(a->text());
        if (a->menu()) {
            // menus that are filled when they open (recent files, windows)
            emit a->menu()->aboutToShow();
            collect(a->menu(), full, depth + 1);
        } else if (a->isEnabled()) {
            const bool known = std::any_of(d_entries.cbegin(), d_entries.cend(),
                                           [a](const Entry &e) { return e.action == a; });
            if (!known)
                d_entries.append({ a, full });
        }
    }
}

int CommandPalette::score(const QString &text, const QString &typed)
{
    const QStringList words = typed.simplified().split(' ', Qt::SkipEmptyParts);
    const QString name = text.section(" > ", -1);
    int s = 0;
    for (const QString &w : words) {
        int i = name.indexOf(w, 0, Qt::CaseInsensitive);
        if (i == 0)
            s += 0;
        else if (i > 0)
            s += name.at(i - 1).isLetterOrNumber() ? 4 : 1;
        else if (text.contains(w, Qt::CaseInsensitive))
            s += 8;
        else
            return -1;
    }
    return s;
}

void CommandPalette::filter(const QString &typed)
{
    QList<QPair<int, int>> hits;
    for (int i = 0; i < d_entries.size(); ++i) {
        const int s = score(d_entries[i].path, typed);
        if (s >= 0)
            hits.append({ s, i });
    }
    int recent = 0; // the commands used last come first while nothing is typed
    if (typed.trimmed().isEmpty()) {
        for (auto &h : hits) {
            const int k = d_recent.indexOf(d_entries[h.second].path);
            h.first = k < 0 ? int(d_recent.size()) : k;
            recent += (k >= 0);
        }
    }
    std::stable_sort(hits.begin(), hits.end(), [](const auto &a, const auto &b) { return a.first < b.first; });
    d_list->clear();
    QPixmap blank(16, 16); // keeps the texts of entries without an icon in line with the others
    blank.fill(Qt::transparent);
    for (const auto &h : hits) {
        const Entry &e = d_entries[h.second];
        if (!e.action)
            continue;
        auto *it = new QListWidgetItem(e.action->icon().isNull() ? QIcon(blank) : e.action->icon(),
                                       e.path, d_list);
        it->setData(EntryRole, h.second);
        it->setData(NameRole, e.path.section(" > ", -1));
        it->setData(MenuRole, e.path.section(" > ", 0, -2).replace(" > ", QString::fromUtf8(" › ")));
        it->setData(KeyRole, e.action->shortcut().toString(QKeySequence::NativeText));
        it->setData(LastRecentRole, recent > 0 && d_list->count() == recent);
        it->setToolTip(e.action->toolTip());
    }
    d_list->setCurrentRow(0);
    fitHeight();
}

void CommandPalette::accept()
{
    if (QListWidgetItem *it = d_list->currentItem()) {
        const Entry &e = d_entries[it->data(EntryRole).toInt()];
        d_chosen = e.action;
        d_recent.removeAll(e.path);
        d_recent.prepend(e.path);
        d_recent = d_recent.mid(0, 5);
    }
    if (d_chosen)
        QDialog::accept();
}

bool CommandPalette::eventFilter(QObject *o, QEvent *e)
{
    if (o == d_edit && e->type() == QEvent::KeyPress) {
        const int key = static_cast<QKeyEvent *>(e)->key();
        int step = 0;
        if (key == Qt::Key_Down)
            step = 1;
        else if (key == Qt::Key_Up)
            step = -1;
        else if (key == Qt::Key_PageDown)
            step = 10;
        else if (key == Qt::Key_PageUp)
            step = -10;
        if (step && d_list->count()) {
            d_list->setCurrentRow(qBound(0, d_list->currentRow() + step, d_list->count() - 1));
            return true;
        }
    }
    return QDialog::eventFilter(o, e);
}
