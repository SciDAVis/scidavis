/***************************************************************************
    File                 : TranslateCurveTool.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006,2007 by Ion Vasilief,
                           Tilman Benkert, Knut Franke
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net,
                           knut.franke*gmx.de
    Description          : Plot tool for translating curves.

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
#include "TranslateCurveTool.h"
#include "Graph.h"
#include "PlotCurve.h"
#include "FunctionCurve.h"
#include "ApplicationWindow.h"
#include "DataPickerTool.h"
#include "ScreenPickerTool.h"
#include <QMessageBox>
#include <QLocale>
#include <qwt_plot_curve.h>
#include "core/column/Column.h"

#include <stdexcept>
using namespace std;

TranslateCurveTool::TranslateCurveTool(Graph *graph, ApplicationWindow *app, Direction dir,
                                       const QObject *status_target, const char *status_slot)
    : PlotToolInterface(graph),
      d_dir(dir),
      d_sub_tool(nullptr),
      d_selected_curve(nullptr),
      d_app(app)
{
    if (status_target)
        connect(this, SIGNAL(statusText(const QString &)), status_target, status_slot);

    // Phase 1: select curve point
    d_sub_tool = new DataPickerTool(d_graph, app, DataPickerTool::Display, this,
                                    SIGNAL(statusText(const QString &)));
    connect((DataPickerTool *)d_sub_tool, SIGNAL(selected(QwtPlotCurve *, int)), this,
            SLOT(selectCurvePoint(QwtPlotCurve *, int)));
}

TranslateCurveTool::~TranslateCurveTool()
{
    delete d_sub_tool;
    d_sub_tool = nullptr;
}

void TranslateCurveTool::selectCurvePoint(QwtPlotCurve *curve, int point_index)
{
    d_selected_curve = curve;
    d_curve_point = QPointF(curveX(curve, point_index), curveY(curve, point_index));
    if (auto *qobj = dynamic_cast<QObject *>(d_sub_tool))
        qobj->deleteLater();
    else
        delete d_sub_tool;
    d_sub_tool = nullptr;

    // Phase 2: select destination
    d_sub_tool = new ScreenPickerTool(d_graph, this, SIGNAL(statusText(const QString &)));
    connect((ScreenPickerTool *)d_sub_tool, SIGNAL(selected(const QPointF &)), this,
            SLOT(selectDestination(const QPointF &)));
    emit statusText(tr("Curve selected! Move cursor and click to choose a point and "
                       "double-click/press 'Enter' to finish!"));
}

void TranslateCurveTool::selectDestination(const QPointF &point)
{
    if (auto *qobj = dynamic_cast<QObject *>(d_sub_tool))
        qobj->deleteLater();
    else
        delete d_sub_tool;
    d_sub_tool = nullptr;
    if (!d_selected_curve)
        return;

    // Phase 3: execute the translation

    if (((PlotCurve *)d_selected_curve)->type() == Graph::Function) {
        if (d_dir == Horizontal) {
            QMessageBox::warning(d_graph, tr("Warning"),
                                 tr("This operation cannot be performed on function curves."));
        } else {
            FunctionCurve *func = (FunctionCurve *)d_selected_curve;
            if (func->functionType() == FunctionCurve::Normal) {
                QString formula = func->formulas().first();
                double d = point.y() - d_curve_point.y();
                if (d > 0)
                    func->setFormula(formula + "+" + QString::number(d, 'g', 15));
                else
                    func->setFormula(formula + QString::number(d, 'g', 15));
                func->loadData();
            }
        }
        d_graph->setActiveTool(NULL);
        return;
    } else {
        DataCurve *c = (DataCurve *)d_selected_curve;
        double d;
        QString col_name;
        switch (d_dir) {
        case Vertical: {
            col_name = c->title().text();
            d = point.y() - d_curve_point.y();
            break;
        }
        case Horizontal: {
            col_name = c->xColumnName();
            d = point.x() - d_curve_point.x();
            break;
        }
        default:
            throw runtime_error("Invalid direction");
        }
        Table *tab = d_app->table(col_name);
        if (!tab)
            return;
        int col = tab->colIndex(col_name);
        if (tab->columnType(col) != SciDAVis::ColumnMode::Numeric) {
            QMessageBox::warning(d_graph, tr("Warning"),
                                 tr("This operation cannot be performed on curves plotted from "
                                    "columns having a non-numerical format."));
            return;
        }

        const int n = int(c->dataSize());
        for (int idx = 0; idx < n; idx++) {
            const int row = c->tableRow(idx);
            if (row >= 0 && !tab->column(col)->isInvalid(row))
                tab->column(col)->setValueAt(
                        row,
                        (d_dir == Horizontal ? curveX(d_selected_curve, idx)
                                             : curveY(d_selected_curve, idx))
                                + d);
        }
        d_app->updateCurves(tab, col_name);
        d_app->modifiedProject();
        d_graph->setActiveTool(NULL);
        // attention: I'm now deleted. Maybe there is a cleaner solution...*/
    }
}
