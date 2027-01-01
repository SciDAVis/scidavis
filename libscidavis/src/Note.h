/***************************************************************************
    File                 : Note.h
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Notes window class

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
#ifndef NOTE_H
#define NOTE_H

#include "MyWidget.h"
#include "CodeEdit.h"

class FindBar;
class QToolBar;
class QAction;
class QToolButton;
class ScriptingEnv;

/*!\brief Notes window class.
 */
class Note : public MyWidget
{
    Q_OBJECT

public:
    Note(ScriptingEnv *env, const QString &label, QWidget *parent = 0, const char *name = 0,
         Qt::WindowFlags f = Qt::Widget);
    ~Note() {};

    void init(ScriptingEnv *env);

public slots:
    QString saveToString(const QString &info);
    void restore(const QStringList &);

    CodeEdit *textWidget() { return te; };
    bool autoexec() const { return autoExec; }
    //! The name of the note decides what it is: x.py a Python script, x.md Markdown
    void setNoteName(const QString &n);
    void setAutoexec(bool);
    //! Run the code in the Python of the IPython console, with its packages and variables
    bool consolePython() const { return te->consoleRun(); }
    void setConsolePython(bool);
    //! Without the IPython console there is nothing to choose
    void setConsoleAvailable(bool);
    bool consoleAvailable() const { return d_console_available; }
    void modifiedNote();

    // CodeEdit methods
    QString text() { return te->toPlainText(); };
    void setText(const QString &s) { te->setText(s); };
    void print() { te->print(); };
    void exportPDF(const QString &fileName) { te->exportPDF(fileName); };
    QString exportASCII(const QString &file = {}) { return te->exportASCII(file); };
    QString importASCII(const QString &file = {}) { return te->importASCII(file); };
    void execute() { te->execute(); };
    bool executeAll() { return te->executeAll(); };
    void evaluate() { te->evaluate(); };
    void insert(const QString &s) { te->insertPlainText(s); }

signals:
    void chooseConsolePython();
    void stopConsoleRuns();

protected:
    void changeEvent(QEvent *e) override;
    bool eventFilter(QObject *o, QEvent *e) override;

private:
    bool d_console_available = false;
    void retranslateBar();
    CodeEdit *te = nullptr;
    FindBar *d_find_bar = nullptr;
    QToolBar *d_run_bar = nullptr;
    QAction *d_act_run = nullptr;
    QAction *d_act_run_all = nullptr;
    QAction *d_act_to_ipy = nullptr;
    QToolButton *d_python_button = nullptr;
    QAction *d_act_python_button = nullptr; //!< the button in the bar, to hide it
    QAction *d_act_builtin = nullptr, *d_act_console = nullptr, *d_act_choose = nullptr;
    QAction *d_act_stop = nullptr;
    bool autoExec = false;
};

#endif
