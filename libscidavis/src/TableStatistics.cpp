/***************************************************************************
        File                 : TableStatistics.cpp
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
#include "TableStatistics.h"
#include "table/TableModel.h"
#include "table/TableView.h"
#include "table/future_Table.h"
#include "table/TableDoubleHeaderView.h"
#include "core/column/Column.h"
#include "core/datatypes/Double2StringFilter.h"

#include <QList>
#include <QMenu>
#include <QContextMenuEvent>
#include <gsl/gsl_statistics.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>

namespace {
//! The numbers are calculated again whenever the base changes, so they stay out of the undo history:
//! there they would be undone instead of the change of the base, and cut off what can be redone.
class NotUndoable
{
public:
    explicit NotUndoable(::future::Table *t) : d_table(t) { d_table->setUndoable(false); }
    ~NotUndoable() { d_table->setUndoable(true); }

private:
    ::future::Table *d_table;
};

const double none = std::numeric_limits<double>::quiet_NaN();
}

TableStatistics::TableStatistics(ScriptingEnv *env, QWidget *parent, Table *base, Type t,
                                 QList<int> targets)
    : Table(env, 1, 1, "", parent, ""), d_type(t)
{
#ifdef LEGACY_CODE_0_2_x
    static_cast<TableModel *>(d_view_widget->model())->setReadOnly(true);
    d_hide_button->hide();
    d_control_tabs->hide();

    d_future_table->action_cut_selection->setEnabled(false);
    d_future_table->action_paste_into_selection->setEnabled(false);
    d_future_table->action_paste_into_selection_transposed->setEnabled(false);
    d_future_table->action_set_formula->setEnabled(false);
    d_future_table->action_clear_selection->setEnabled(false);
    d_future_table->action_recalculate->setEnabled(false);
    d_future_table->action_fill_row_numbers->setEnabled(false);
    d_future_table->action_fill_random->setEnabled(false);
    d_future_table->action_add_column->setEnabled(false);
    d_future_table->action_clear_table->setEnabled(false);
    d_future_table->action_sort_table->setEnabled(false);
    d_future_table->action_dimensions_dialog->setEnabled(false);
    d_future_table->action_insert_columns->setEnabled(false);
    d_future_table->action_remove_columns->setEnabled(false);
    d_future_table->action_clear_columns->setEnabled(false);
    d_future_table->action_add_columns->setEnabled(false);
    d_future_table->action_normalize_columns->setEnabled(false);
    d_future_table->action_normalize_selection->setEnabled(false);
    d_future_table->action_sort_columns->setEnabled(false);
    d_future_table->action_statistics_columns->setEnabled(false);
    d_future_table->action_type_format->setEnabled(false);
    d_future_table->action_edit_description->setEnabled(false);
    d_future_table->action_insert_rows->setEnabled(false);
    d_future_table->action_remove_rows->setEnabled(false);
    d_future_table->action_clear_rows->setEnabled(false);
    d_future_table->action_add_rows->setEnabled(false);
    d_future_table->action_statistics_rows->setEnabled(false);
    d_future_table->action_toggle_tabbar->setEnabled(false);

#endif
    setCaptionPolicy(MyWidget::Both);
    if (!base)
        return;

    d_future_table->setRowCount(targets.size());
    if (d_type == TableStatistics::StatRow) {
        setName(QString(base->name()) + "-" + tr("RowStats"));
        setWindowLabel(tr("Row Statistics of %1").arg(base->name()));
        d_future_table->setColumnCount(9);
        setColName(0, tr("Row"));
        setColName(1, tr("Cols"));
        setColName(2, tr("Mean"));
        setColName(3, tr("StandardDev"));
        setColName(4, tr("Variance"));
        setColName(5, tr("Sum"));
        setColName(6, tr("Max"));
        setColName(7, tr("Min"));
        setColName(8, "N");

        for (int i = 0; i < 9; i++)
            setColumnType(i, SciDAVis::ColumnMode::Numeric);

        Double2StringFilter *pFilter =
                qobject_cast<Double2StringFilter *>(column(0)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
        pFilter = qobject_cast<Double2StringFilter *>(column(1)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
        pFilter = qobject_cast<Double2StringFilter *>(column(8)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
    } else if (d_type == TableStatistics::StatColumn) {
        setName(QString(base->name()) + "-" + tr("ColStats"));
        setWindowLabel(tr("Column Statistics of %1").arg(base->name()));
        d_future_table->setColumnCount(11);
        setColName(0, tr("Col"));
        setColName(1, tr("Rows"));
        setColName(2, tr("Mean"));
        setColName(3, tr("StandardDev"));
        setColName(4, tr("Variance"));
        setColName(5, tr("Sum"));
        setColName(6, tr("iMax"));
        setColName(7, tr("Max"));
        setColName(8, tr("iMin"));
        setColName(9, tr("Min"));
        setColName(10, "N");

        for (int i = 0; i < 2; i++)
            setColumnType(i, SciDAVis::ColumnMode::Text);

        for (int i = 2; i < 11; i++)
            setColumnType(i, SciDAVis::ColumnMode::Numeric);

        Double2StringFilter *pFilter =
                qobject_cast<Double2StringFilter *>(column(6)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
        pFilter = qobject_cast<Double2StringFilter *>(column(8)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
        pFilter = qobject_cast<Double2StringFilter *>(column(10)->outputFilter());
        Q_ASSERT(pFilter != NULL);
        pFilter->setNumDigits(0);
        pFilter->setNumericFormat('f');
    }
    setColPlotDesignation(0, SciDAVis::X);
    attach(base, t, targets);
}

void TableStatistics::attach(Table *base, Type type, const QList<int> &targets)
{
    d_base = base;
    d_type = type;
    d_targets.clear();
    d_columns.clear();
    for (int i : targets) {
        if (d_type == StatRow)
            d_targets << i;
        else if (i >= 0 && i < base->numCols())
            d_columns << base->column(i);
    }
    connect(base, &Table::modifiedData, this, &TableStatistics::update);
    connect(base, &Table::changedColHeader, this, &TableStatistics::renameCol);
    connect(base, &Table::removedCol, this, &TableStatistics::removeCol);
    connect(base->d_future_table, &::future::Table::columnsInserted, this, &TableStatistics::restoreCols);
    restoreCols();
}

QList<Column *> TableStatistics::shownColumns() const
{
    QList<Column *> shown;
    for (const auto &c : d_columns)
        if (c && d_base && d_base->d_future_table && d_base->d_future_table->columnIndex(c) >= 0)
            shown << c;
    return shown;
}

void TableStatistics::show(int col, int destRow, double value)
{
    if (std::isnan(value))
        column(col)->setInvalid(destRow, true);
    else
        column(col)->setValueAt(destRow, value);
}

void TableStatistics::showMeans(int destRow, const std::vector<double> &data)
{
    const size_t n = data.size();
    show(2, destRow, n > 0 ? gsl_stats_mean(data.data(), 1, n) : none);
    // one value has no deviation
    show(3, destRow, n > 1 ? gsl_stats_sd(data.data(), 1, n) : none);
    show(4, destRow, n > 1 ? gsl_stats_variance(data.data(), 1, n) : none);
    show(5, destRow, n > 0 ? std::accumulate(data.begin(), data.end(), 0.0) : none);
}

void TableStatistics::updateRow(int destRow)
{
    const int srcRow = d_targets[destRow];
    std::vector<double> data;
    for (int i = 0; i < d_base->numCols(); i++) {
        const Column *col = d_base->column(i);
        if (col->columnMode() == SciDAVis::ColumnMode::Numeric && srcRow < col->rowCount()
            && !col->isInvalid(srcRow) && !std::isnan(col->valueAt(srcRow)))
            data.push_back(col->valueAt(srcRow));
    }
    column(0)->setValueAt(destRow, srcRow + 1);
    column(1)->setValueAt(destRow, d_base->numCols());
    showMeans(destRow, data);
    show(6, destRow, data.empty() ? none : *std::max_element(data.begin(), data.end()));
    show(7, destRow, data.empty() ? none : *std::min_element(data.begin(), data.end()));
    column(8)->setValueAt(destRow, double(data.size()));
}

void TableStatistics::updateColumn(int destRow, Column *col)
{
    std::vector<double> data;
    std::vector<int> rows;
    if (col->columnMode() == SciDAVis::ColumnMode::Numeric)
        for (int i = 0; i < col->rowCount(); i++)
            if (!col->isInvalid(i) && !std::isnan(col->valueAt(i))) {
                data.push_back(col->valueAt(i));
                rows.push_back(i + 1);
            }
    column(0)->setTextAt(destRow, col->name());
    column(1)->setTextAt(destRow, "[1:" + QString::number(col->rowCount()) + "]");
    showMeans(destRow, data);
    // max_element and min_element give the first of equal values
    const auto max = std::max_element(data.begin(), data.end()), min = std::min_element(data.begin(), data.end());
    const bool any = !data.empty();
    show(6, destRow, any ? rows[max - data.begin()] : none);
    show(7, destRow, any ? *max : none);
    show(8, destRow, any ? rows[min - data.begin()] : none);
    show(9, destRow, any ? *min : none);
    column(10)->setValueAt(destRow, double(data.size()));
}

void TableStatistics::update(Table *t, const QString &colName)
{
    if (!d_base || t != d_base || numCols() < (d_type == StatRow ? 9 : 11))
        return;

    const NotUndoable guard(d_future_table);
    if (d_type == StatRow) {
        for (int i = 0; i < d_targets.size(); i++)
            updateRow(i);
    } else {
        const QList<Column *> shown = shownColumns();
        for (int i = 0; i < shown.size(); i++)
            if (colName.isEmpty() || colName == d_base->colName(d_base->d_future_table->columnIndex(shown[i])))
                updateColumn(i, shown[i]);
    }

    for (int i = 0; i < numCols(); i++)
        emit modifiedData(this, Table::colName(i));
}

void TableStatistics::renameCol(const QString &, const QString &)
{
    if (d_type == StatRow || numCols() < 1)
        return;
    const NotUndoable guard(d_future_table);
    const QList<Column *> shown = shownColumns();
    for (int i = 0; i < shown.size(); i++)
        column(0)->setTextAt(i, shown[i]->name());
}

void TableStatistics::removeCol(const QString &)
{
    // the name in the signal is of the column that took the place of the removed one
    restoreCols();
}

void TableStatistics::restoreCols()
{
    if (!d_base || !d_base->d_future_table)
        return;
    {
        const NotUndoable guard(d_future_table);
        d_future_table->setRowCount(d_type == StatRow ? d_targets.size() : shownColumns().size());
    }
    update(d_base, QString());
}

QString TableStatistics::sourceLine() const
{
    if (!d_base)
        return QString();
    QString s = "<StatisticsOf>\t" + d_base->name() + "\t" + (d_type == StatRow ? "row" : "col");
    if (d_type == StatRow) {
        for (int i : d_targets)
            s += "\t" + QString::number(i);
    } else {
        for (Column *c : shownColumns())
            s += "\t" + QString::number(d_base->d_future_table->columnIndex(c));
    }
    return s + "\n";
}

#ifdef LEGACY_CODE_0_2_x
bool TableStatistics::eventFilter(QObject *watched, QEvent *event)
{
    QHeaderView *v_header = d_view_widget->verticalHeader();

    if (event->type() == QEvent::ContextMenu) {
        QContextMenuEvent *cm_event = static_cast<QContextMenuEvent *>(event);
        QPoint global_pos = cm_event->globalPos();
        if (watched == v_header) {
            // no enabled actions for rows
        } else if (watched == d_horizontal_header) {
            QMenu context_menu;

            if (d_future_table->d_plot_menu) {
                context_menu.addMenu(d_future_table->d_plot_menu);
                context_menu.addSeparator();
            }

            QMenu *submenu = new QMenu(tr("S&et Column(s) As"));
            submenu->addAction(d_future_table->action_set_as_x);
            submenu->addAction(d_future_table->action_set_as_y);
            submenu->addAction(d_future_table->action_set_as_z);
            submenu->addSeparator();
            submenu->addAction(d_future_table->action_set_as_xerr);
            submenu->addAction(d_future_table->action_set_as_yerr);
            submenu->addSeparator();
            submenu->addAction(d_future_table->action_set_as_none);
            context_menu.addMenu(submenu);
            context_menu.addSeparator();

            connect(&context_menu, SIGNAL(aboutToShow()), d_future_table,
                    SLOT(adjustActionNames()));
            context_menu.addAction(d_future_table->action_toggle_comments);

            context_menu.exec(global_pos);
        } else if (watched == d_view_widget) {
            QMenu context_menu;

            if (d_future_table->d_plot_menu) {
                context_menu.addMenu(d_future_table->d_plot_menu);
                context_menu.addSeparator();
            }

            context_menu.addAction(d_future_table->action_copy_selection);
            context_menu.addSeparator();
            context_menu.addSeparator();

            connect(&context_menu, SIGNAL(aboutToShow()), d_future_table,
                    SLOT(adjustActionNames()));
            context_menu.addAction(d_future_table->action_toggle_comments);
            context_menu.addSeparator();
            context_menu.addAction(d_future_table->action_select_all);
            context_menu.addSeparator();
            context_menu.addAction(d_future_table->action_go_to_cell);

            context_menu.exec(global_pos);
        } else
            return TableView::eventFilter(watched, event);

        return true;
    } else
        return TableView::eventFilter(watched, event);
}
#endif
