/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "MessageBoxLook.h"

#include <QApplication>
#include <QDialogButtonBox>
#include <QEvent>
#include <QGridLayout>
#include <QLabel>
#include <QMessageBox>
#include <QPainter>
#include <QPushButton>
#include <QRegularExpression>
#include <QStyle>

namespace {
const int kMargin = 20, kStrip = 10, kIcon = 32, kButton = 86;
}

void MessageBoxLook::install()
{
    static MessageBoxLook *look = nullptr;
    if (!look) {
        look = new MessageBoxLook(qApp);
        qApp->installEventFilter(look);
    }
}

bool MessageBoxLook::eventFilter(QObject *o, QEvent *e)
{
    if (e->type() == QEvent::Polish) {
        if (auto *b = qobject_cast<QMessageBox *>(o))
            arrange(b);
    } else if (e->type() == QEvent::Paint) {
        if (auto *b = qobject_cast<QMessageBox *>(o))
            paintStrip(b);
    }
    return false;
}

void MessageBoxLook::arrange(QMessageBox *b)
{
    if (b->property("arranged").toBool())
        return;
    b->setProperty("arranged", true);

    // old messages continue on the next line with a space, which looks like a crooked margin
    const QString text = b->text();
    if (!Qt::mightBeRichText(text)) {
        static const QRegularExpression indent("\n[ \t]+(?=\\S)");
        b->setText(QString(text).replace(indent, "\n"));
    }

    QStyle::StandardPixmap sp = QStyle::SP_CustomBase;
    switch (b->icon()) {
    case QMessageBox::Information: sp = QStyle::SP_MessageBoxInformation; break;
    case QMessageBox::Warning: sp = QStyle::SP_MessageBoxWarning; break;
    case QMessageBox::Critical: sp = QStyle::SP_MessageBoxCritical; break;
    case QMessageBox::Question: sp = QStyle::SP_MessageBoxQuestion; break;
    default: break;
    }
    if (auto *icon = b->findChild<QLabel *>("qt_msgboxex_icon_label")) {
        if (sp != QStyle::SP_CustomBase)
            icon->setPixmap(b->style()->standardIcon(sp, nullptr, b).pixmap(QSize(kIcon, kIcon), b->devicePixelRatio()));
        icon->setAlignment(Qt::AlignLeft | Qt::AlignTop);
    }
    if (auto *label = b->findChild<QLabel *>("qt_msgbox_label")) {
        label->setAlignment(Qt::AlignLeft | Qt::AlignVCenter);
        label->setContentsMargins(4, 0, 0, 0);
    }

    auto *box = b->findChild<QDialogButtonBox *>();
    if (!box)
        return;
    if (b->buttons().isEmpty())
        b->addButton(QMessageBox::Ok);
    for (QAbstractButton *button : b->buttons())
        button->setMinimumWidth(kButton);
    box->setCenterButtons(false);
    if (auto *grid = qobject_cast<QGridLayout *>(b->layout())) {
        grid->setContentsMargins(kMargin, kMargin, kMargin, kStrip);
        // One line stands level with the middle of the icon. Not label->setMinimumHeight(): that would
        // replace the height the label asks for and cut longer texts.
        grid->setRowMinimumHeight(0, kIcon);
        box->setContentsMargins(0, kMargin + kStrip, 0, 0);
    }
}

void MessageBoxLook::paintStrip(QMessageBox *b)
{
    auto *box = b->findChild<QDialogButtonBox *>();
    if (!box || !b->property("arranged").toBool())
        return;
    const int top = box->geometry().top() + box->contentsMargins().top() - kStrip;
    QPainter p(b);
    p.fillRect(0, 0, b->width(), top, b->palette().color(QPalette::Base));
    p.fillRect(0, top, b->width(), b->height() - top, b->palette().color(QPalette::Window));
}
