#ifndef COMBOSEARCH_H
#define COMBOSEARCH_H

#include <QComboBox>
#include <QCompleter>
#include <QLineEdit>
#include <QEvent>
#include <QTimer>

//! A long list (functions, column references) is typed rather than scrolled: the combo box becomes
//! editable, the text is matched anywhere in the item (case-insensitive) and the drop-down list stays
//! short, as a normal scrolling list instead of one menu as tall as the screen.
//! selects the whole text when the field gets the focus, so that typing replaces the old entry
class SelectAllOnFocus : public QObject
{
public:
    explicit SelectAllOnFocus(QLineEdit *edit) : QObject(edit), d_edit(edit) {}

protected:
    bool eventFilter(QObject *, QEvent *e) override
    {
        if (e->type() == QEvent::FocusIn || e->type() == QEvent::MouseButtonRelease) {
            if (!d_edit->hasSelectedText())
                QTimer::singleShot(0, d_edit, &QLineEdit::selectAll);
        }
        return false;
    }

private:
    QLineEdit *d_edit;
};

inline void makeSearchableCombo(QComboBox *box)
{
    box->setEditable(true);
    box->setInsertPolicy(QComboBox::NoInsert);
    box->setMaxVisibleItems(12);
    box->setStyleSheet("QComboBox { combobox-popup: 0; }");
    QCompleter *c = new QCompleter(box->model(), box);
    c->setCompletionColumn(box->modelColumn());
    c->setCaseSensitivity(Qt::CaseInsensitive);
    c->setFilterMode(Qt::MatchContains);
    c->setCompletionMode(QCompleter::PopupCompletion);
    c->setMaxVisibleItems(12);
    box->setCompleter(c);
    box->lineEdit()->installEventFilter(new SelectAllOnFocus(box->lineEdit()));
}

#endif
