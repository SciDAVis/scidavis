/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef NOTEBOOK_H
#define NOTEBOOK_H

#include <QByteArray>
#include <QString>

/*! Jupyter notebooks (.ipynb) as the text of a note and back.
 *
 * In a script a cell starts with "# %%" and a text cell with "# %% [markdown]", its lines commented: the format that
 * VS Code, Spyder and Jupytext use. Results are not shown in a note. */
namespace Notebook {
//! Text of a note; error is set (and the text is null) if json is not a notebook
QString toNote(const QByteArray &json, bool markdownNote, QString *error);
//! Notebook of a note. Results of cells that did not change are taken from old, the notebook to be replaced.
QByteArray fromNote(const QString &text, bool markdownNote, const QByteArray &old = QByteArray());
}

#endif
