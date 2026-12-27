/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "FindBar.h"
#include "CodeEdit.h"

#include <QCheckBox>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QToolButton>
#include <QVBoxLayout>

FindBar::FindBar(CodeEdit *editor, QWidget *parent) : QWidget(parent), d_editor(editor)
{
    setObjectName("findBar");
    d_find = new QLineEdit(this);
    d_find->setObjectName("findText");
    d_find->setPlaceholderText(tr("Find"));
    d_find->setClearButtonEnabled(true);
    d_replace = new QLineEdit(this);
    d_replace->setObjectName("replaceText");
    d_replace->setPlaceholderText(tr("Replace with"));
    d_case = new QCheckBox(tr("Match case"), this);
    d_word = new QCheckBox(tr("Whole words"), this);
    d_info = new QLabel(this);
    auto button = [this](const QString &text, const QString &tip, const char *name) {
        auto *b = new QToolButton(this);
        b->setText(text);
        b->setToolTip(tip);
        b->setObjectName(name);
        b->setAutoRaise(true);
        return b;
    };
    auto *prev = button(QString::fromUtf8("▲"), tr("Previous (Shift+F3)"), "findPrevious");
    auto *next = button(QString::fromUtf8("▼"), tr("Next (F3)"), "findNext");
    auto *close = button(QString::fromUtf8("✕"), tr("Close (Esc)"), "findClose");
    auto *one = button(tr("Replace"), QString(), "replaceOne");
    auto *all = button(tr("Replace all"), QString(), "replaceAll");

    auto *top = new QHBoxLayout();
    top->addWidget(d_find, 1);
    for (QWidget *w : std::initializer_list<QWidget *> { prev, next, d_case, d_word, d_info, close })
        top->addWidget(w);
    d_replace_row = new QWidget(this);
    auto *bottom = new QHBoxLayout(d_replace_row);
    bottom->setContentsMargins(0, 0, 0, 0);
    bottom->addWidget(d_replace, 1);
    bottom->addWidget(one);
    bottom->addWidget(all);
    auto *l = new QVBoxLayout(this);
    l->setContentsMargins(4, 2, 4, 2);
    l->setSpacing(2);
    l->addLayout(top);
    l->addWidget(d_replace_row);

    connect(d_find, &QLineEdit::textEdited, this, &FindBar::findTyped);
    connect(d_case, &QCheckBox::toggled, this, &FindBar::findTyped);
    connect(d_word, &QCheckBox::toggled, this, &FindBar::findTyped);
    connect(prev, &QToolButton::clicked, this, [this]() { find(false); });
    connect(next, &QToolButton::clicked, this, [this]() { find(true); });
    connect(close, &QToolButton::clicked, this, &FindBar::closeBar);
    connect(one, &QToolButton::clicked, this, &FindBar::replaceOne);
    connect(all, &QToolButton::clicked, this, &FindBar::replaceAll);
    hide();
}

void FindBar::open(bool replace)
{
    const QString sel = d_editor->selectedText();
    if (!sel.isEmpty() && !sel.contains('\n') && !sel.contains('\r'))
        d_find->setText(sel);
    d_info->clear();
    d_replace_row->setVisible(replace);
    show();
    d_find->setFocus();
    d_find->selectAll();
}

bool FindBar::search(bool forward, int line, int index)
{
    if (d_find->text().isEmpty()) {
        d_info->clear();
        return false;
    }
    const bool ok = d_editor->findFirst(d_find->text(), false, d_case->isChecked(), d_word->isChecked(), true,
                                        forward, line, index);
    d_info->setText(ok ? QString() : tr("Not found"));
    return ok;
}

bool FindBar::find(bool forward)
{
    int l1, i1, l2, i2;
    d_editor->getSelection(&l1, &i1, &l2, &i2);
    if (l1 < 0) {
        d_editor->getCursorPosition(&l1, &i1);
        l2 = l1;
        i2 = i1;
    }
    return forward ? search(true, l2, i2) : search(false, l1, i1);
}

//! while the text is typed the found place grows instead of jumping to the next one
void FindBar::findTyped()
{
    int l1, i1, l2, i2;
    d_editor->getSelection(&l1, &i1, &l2, &i2);
    if (l1 < 0)
        d_editor->getCursorPosition(&l1, &i1);
    search(true, l1, i1);
}

void FindBar::replaceOne()
{
    const auto cs = d_case->isChecked() ? Qt::CaseSensitive : Qt::CaseInsensitive;
    if (!d_find->text().isEmpty() && d_editor->selectedText().compare(d_find->text(), cs) == 0) {
        d_editor->replaceSelectedText(d_replace->text());
        // the cursor stands after the new text: the next search does not find it again
    }
    find(true);
}

int FindBar::replaceAll()
{
    if (d_find->text().isEmpty())
        return 0;
    int n = 0, line = 0, index = 0;
    d_editor->beginUndoAction();
    // no wrapping: a replacement that contains the searched text must not be found again
    while (d_editor->findFirst(d_find->text(), false, d_case->isChecked(), d_word->isChecked(), false, true, line,
                               index, false)) {
        d_editor->replaceSelectedText(d_replace->text());
        d_editor->getCursorPosition(&line, &index);
        ++n;
    }
    d_editor->endUndoAction();
    d_info->setText(tr("Replaced: %1").arg(n));
    return n;
}

void FindBar::closeBar()
{
    hide();
    d_editor->setFocus();
}

void FindBar::keyPressEvent(QKeyEvent *e)
{
    const bool shift = e->modifiers() & Qt::ShiftModifier;
    if (e->key() == Qt::Key_Escape)
        closeBar();
    else if (e->key() == Qt::Key_F3)
        find(!shift);
    else if (e->key() == Qt::Key_Return || e->key() == Qt::Key_Enter) {
        if (d_replace->hasFocus())
            replaceOne();
        else
            find(!shift);
    } else
        QWidget::keyPressEvent(e);
}
