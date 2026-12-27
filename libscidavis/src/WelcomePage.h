/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef WELCOMEPAGE_H
#define WELCOMEPAGE_H

#include <QDialog>
#include <QStringList>

class QCheckBox;

//! First steps when the program starts without a project: recent projects, import, new windows, examples
class WelcomePage : public QDialog
{
    Q_OBJECT
public:
    WelcomePage(const QStringList &recentProjects, const QStringList &examples, bool showAtStart,
              QWidget *parent = nullptr);

Q_SIGNALS:
    void openFile(const QString &file);
    void command(const QString &id); //!< "open", "import", "wizard", "function", "palette"
    void showAtStartChanged(bool on);
};

#endif
