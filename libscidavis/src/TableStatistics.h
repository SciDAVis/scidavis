/***************************************************************************
        File                 : TableStatistics.h
        Project              : SciDAVis
--------------------------------------------------------------------
        Copyright            : (C) 2006 by Knut Franke
        Email (use @ for *)  : knut.franke*gmx.de
        Description          : Table subclass that displays statistics on
                               columns or rows of another table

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
#ifndef TABLE_STATISTICS_H
#define TABLE_STATISTICS_H

#include "Table.h"

#include <QPointer>

#include <vector>

/*!\brief Table that computes and displays statistics on another Table.
 *
 * \section tablestats_future Future Plans
 * Make it possible to add new columns/rows to be monitored.
 */
class TableStatistics : public Table
{
    Q_OBJECT

public:
    //! supported statistics types
    enum Type { StatRow, StatColumn };
    //! Without a base (while a project is opened) it is an empty table until attach()
    TableStatistics(ScriptingEnv *env, QWidget *parent, Table *base, Type, QList<int> targets);
    //! Follow the rows or columns (targets) of base
    void attach(Table *base, Type type, const QList<int> &targets);
    //! The line before <table> in a project file that says what the statistics are of; empty without a base
    QString sourceLine() const;
    //! return the type of statistics
    Type type() const { return d_type; }
    //! return the base table of which statistics are displayed
    Table *base() const { return d_base; }

public slots:
    //! update statistics after a column has changed (to be connected with Table::modifiedData)
    void update(Table *, const QString &colName);
    //! handle renaming of columns (to be connected with Table::changedColHeader)
    void renameCol(const QString &, const QString &);
    //! remove statistics of removed columns (to be connected with Table::removedCol)
    void removeCol(const QString &);
    //! a removed column came back (undo)
    void restoreCols();

protected:
    bool eventFilter(QObject *watched, QEvent *event);

private:
    //! the columns that are in the base now, in the order of the rows
    QList<Column *> shownColumns() const;
    void updateRow(int destRow);
    void updateColumn(int destRow, Column *col);
    //! A value into a cell; the cell is empty if there is none (NaN)
    void show(int col, int destRow, double value);
    //! mean, standard deviation, variance and sum into the columns 2 to 5
    void showMeans(int destRow, const std::vector<double> &data);

    QPointer<Table> d_base;
    Type d_type;
    QList<int> d_targets; //!< rows (StatRow)
    QList<QPointer<Column>> d_columns; //!< StatColumn: not numbers, columns can be moved, removed and come back
};

#endif
