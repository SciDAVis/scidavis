/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef COMMANDPALETTE_H
#define COMMANDPALETTE_H

#include <QAction>
#include <QDialog>
#include <QList>
#include <QPointer>
#include <QStringList>

class QLabel;
class QLineEdit;
class QListWidget;
class QMenuBar;

//! Search over all entries of the main menu (Ctrl+Shift+P): type a few letters, Enter runs the command
class CommandPalette : public QDialog
{
    Q_OBJECT
public:
    //! recent: paths of the commands used last, the newest first; they lead the list
    CommandPalette(QMenuBar *bar, const QStringList &recent = QStringList(), QWidget *parent = nullptr);
    //! recent with the chosen command in front
    QStringList recent() const { return d_recent; }
    //! the command chosen by the user (null: cancelled); run it after the dialog is closed
    QAction *chosen() const { return d_chosen; }
    //! rank of text for the typed words: -1 = no match, smaller is better
    static int score(const QString &text, const QString &typed);

protected:
    bool eventFilter(QObject *o, QEvent *e) override;
    void paintEvent(QPaintEvent *) override;

private:
    struct Entry
    {
        QPointer<QAction> action;
        QString path;
    };
    void collect(QWidget *menu, const QString &path, int depth);
    void filter(const QString &typed);
    void accept() override;
    void fitHeight();

    QList<Entry> d_entries;
    QPointer<QAction> d_chosen;
    QStringList d_recent;
    QLabel *d_empty;
    QLineEdit *d_edit;
    QListWidget *d_list;
};

#endif
