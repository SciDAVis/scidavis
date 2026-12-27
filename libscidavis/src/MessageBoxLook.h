/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef MESSAGEBOXLOOK_H
#define MESSAGEBOXLOOK_H

#include <QObject>

class QMessageBox;

//! Gives every message box the layout of Windows: small icon, text on the left, buttons on a strip below
class MessageBoxLook : public QObject
{
    Q_OBJECT
public:
    static void install();
    bool eventFilter(QObject *o, QEvent *e) override;

private:
    using QObject::QObject;
    void arrange(QMessageBox *b);
    void paintStrip(QMessageBox *b);
};

#endif
