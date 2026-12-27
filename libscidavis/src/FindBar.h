/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef FINDBAR_H
#define FINDBAR_H

#include <QWidget>

class CodeEdit;
class QCheckBox;
class QLabel;
class QLineEdit;

//! Find and replace under the text of a note (Ctrl+F, Ctrl+H; F3 / Shift+F3 next / previous; Esc closes)
class FindBar : public QWidget
{
    Q_OBJECT
public:
    FindBar(CodeEdit *editor, QWidget *parent = nullptr);

public Q_SLOTS:
    void open(bool replace);
    bool find(bool forward = true);
    void replaceOne();
    int replaceAll();
    void closeBar();

protected:
    void keyPressEvent(QKeyEvent *e) override;

private:
    void findTyped();
    bool search(bool forward, int line, int index);
    CodeEdit *d_editor;
    QLineEdit *d_find, *d_replace;
    QCheckBox *d_case, *d_word;
    QLabel *d_info;
    QWidget *d_replace_row;
};

#endif
