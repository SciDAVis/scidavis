/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "WelcomePage.h"
#include "SvgIcon.h"

#include <QCheckBox>
#include <QCommandLinkButton>
#include <QDialogButtonBox>
#include <QDir>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>
#include <QVBoxLayout>

WelcomePage::WelcomePage(const QStringList &recentProjects, const QStringList &examples, bool showAtStart,
                     QWidget *parent)
    : QDialog(parent)
{
    setObjectName("StartPage");
    setAttribute(Qt::WA_DeleteOnClose);
    setWindowTitle(tr("Start page"));
    resize(760, 440);

    auto *left = new QVBoxLayout();
    const struct
    {
        const char *id, *icon;
        QString text, hint;
    } commands[] = {
        { "import", "import", tr("Import data..."), tr("A text file: CSV, TXT, DAT. You can also drop files on the window.") },
        { "open", "fileopen", tr("Open a project..."), QString() },
        { "function", "fx", tr("Plot a function..."), tr("A curve given by a formula") },
        { "palette", "zoom", tr("Find a command..."), tr("Ctrl+Shift+P searches all menus by name") },
        { "empty", "table", tr("Empty table"), tr("Close this page and type the data") },
    };
    for (const auto &c : commands) {
        auto *b = new QCommandLinkButton(c.text, c.hint, this);
        b->setObjectName(QString("start_") + c.id);
        b->setIcon(themeIcon(c.icon)); // the arrow of the style is black in the dark theme too
        const QString id = c.id;
        connect(b, &QCommandLinkButton::clicked, this, [this, id]() {
            close();
            if (id != "empty")
                emit command(id);
        });
        left->addWidget(b);
    }
    left->addStretch();

    auto *right = new QVBoxLayout();
    auto fileList = [this, right](const QString &title, const QStringList &files, const QString &none, int stretch) {
        right->addWidget(new QLabel("<b>" + title + "</b>", this));
        auto *list = new QListWidget(this);
        for (const QString &f : files) {
            if (!QFileInfo::exists(f))
                continue;
            auto *it = new QListWidgetItem(QFileInfo(f).fileName(), list);
            it->setToolTip(QDir::toNativeSeparators(f));
            it->setData(Qt::UserRole, f);
        }
        if (!list->count()) {
            auto *it = new QListWidgetItem(none, list);
            it->setFlags(Qt::NoItemFlags);
        }
        auto open = [this](QListWidgetItem *it) {
            const QString f = it->data(Qt::UserRole).toString();
            if (f.isEmpty())
                return;
            close();
            emit openFile(f);
        };
        connect(list, &QListWidget::itemActivated, this, open);
        right->addWidget(list, stretch);
        return list;
    };
    fileList(tr("Recent projects"), recentProjects, tr("No projects yet"), 2)->setObjectName("recentList");
    fileList(tr("Examples"), examples, tr("No examples found"), 1)->setObjectName("exampleList");
    right->addWidget(new QLabel("<small>" + tr("Double-click to open") + "</small>", this));

    auto *cols = new QHBoxLayout();
    cols->addLayout(left, 1);
    cols->addLayout(right, 1);
    auto *atStart = new QCheckBox(tr("Show this page when the program starts"), this);
    atStart->setChecked(showAtStart);
    connect(atStart, &QCheckBox::toggled, this, &WelcomePage::showAtStartChanged);
    auto *box = new QDialogButtonBox(QDialogButtonBox::Close, this);
    connect(box, &QDialogButtonBox::rejected, this, &QDialog::close);
    auto *bottom = new QHBoxLayout();
    bottom->addWidget(atStart);
    bottom->addStretch();
    bottom->addWidget(box);
    auto *l = new QVBoxLayout(this);
    l->addLayout(cols, 1);
    l->addLayout(bottom);
}
