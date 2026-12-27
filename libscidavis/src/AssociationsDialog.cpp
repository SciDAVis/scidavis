/***************************************************************************
    File                 : AssociationsDialog.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Plot associations dialog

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
#include "AssociationsDialog.h"
#include "Table.h"
#include "FunctionCurve.h"
#include "PlotCurve.h"
#include "QwtErrorPlotCurve.h"
#include "VectorCurve.h"

#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QTableWidget>
#include <QHeaderView>
#include <QCheckBox>
#include <QEvent>
#include <QKeyEvent>
#include <QLayout>
#include <QApplication>
#include <QMessageBox>

AssociationsDialog::AssociationsDialog(QWidget *parent, Qt::WindowFlags fl)
    : QDialog(parent, fl), tables(nullptr), active_table(nullptr), graph(nullptr)
{
    setWindowTitle(tr("Plot Associations"));
    setSizeGripEnabled(true);
    setFocus();

    QVBoxLayout *vl = new QVBoxLayout();

    QHBoxLayout *hbox1 = new QHBoxLayout();
    hbox1->addWidget(new QLabel(tr("Spreadsheet: ")));

    tableCaptionLabel = new QLabel();
    hbox1->addWidget(tableCaptionLabel);
    vl->addLayout(hbox1);

    table = new QTableWidget(3, 5);
    table->verticalHeader()->hide();
    table->horizontalHeader()->setSectionsClickable(false);
    table->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
    table->verticalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);

    table->setMaximumHeight(8 * table->rowHeight(0));
    table->setHorizontalHeaderLabels(QStringList() << tr("Column") << tr("X") << tr("Y")
                                                   << tr("xErr") << tr("yErr"));
    vl->addWidget(table);

    associations = new QListWidget();
    associations->setSelectionMode(QListWidget::SingleSelection);
    vl->addWidget(associations);

    btnApply = new QPushButton(tr("&Update curves"));
    btnOK = new QPushButton(tr("&OK"));
    btnOK->setDefault(true);
    btnCancel = new QPushButton(tr("&Cancel"));

    QHBoxLayout *hbox2 = new QHBoxLayout();
    hbox2->addStretch();
    hbox2->addWidget(btnApply);
    hbox2->addWidget(btnOK);
    hbox2->addWidget(btnCancel);
    vl->addStretch();
    vl->addLayout(hbox2);
    setLayout(vl);

    active_table = 0;

    connect(associations, SIGNAL(currentRowChanged(int)), this, SLOT(updateTable(int)));
    connect(btnOK, SIGNAL(clicked()), this, SLOT(accept()));
    connect(btnCancel, SIGNAL(clicked()), this, SLOT(close()));
    connect(btnApply, SIGNAL(clicked()), this, SLOT(updateCurves()));
}

void AssociationsDialog::accept()
{
    // without a change the graph stays as it is: an update would also reset the scales of the user
    bool changed = false;
    for (int i = 0; graph && i < associations->count(); i++) {
        auto *c = (DataCurve *)graph->curve(dataCurvesList[i]);
        changed |= c && c->type() != Graph::Function
                && c->shownAssociation() != associations->item(i)->text();
    }
    if (changed)
        updateCurves();
    close();
}

void AssociationsDialog::updateCurves()
{
    if (!graph)
        return;

    QApplication::setOverrideCursor(Qt::WaitCursor);

    // the error bars last: they look for the curve they belong to by its new columns
    for (bool bars : { false, true })
        for (int i = 0; i < associations->count(); i++) {
            const QString text = associations->item(i)->text();
            if (bars == (text.contains("(xErr)") || text.contains("(yErr)")))
                changePlotAssociation(i, text);
        }
    graph->updatePlot();

    QApplication::restoreOverrideCursor();
}

void AssociationsDialog::changePlotAssociation(int curve, const QString &shown)
{
    DataCurve *c = (DataCurve *)graph->curve(dataCurvesList[curve]); // c_keys[curve]);
    if (!c || c->type() == Graph::Function)
        return;

    if (c->shownAssociation() == shown)
        return;

    const QString text = plotAssociation(shown);
    QStringList lst = text.split(",", Qt::SkipEmptyParts);
    if (lst.count() == 1) { // histograms, pies and boxes: one column, no X
        c->setTitle(lst[0].remove("(Y)"));
        c->loadData();
    } else if (lst.count() == 2) {
        c->setXColumnName(lst[0].remove("(X)"));
        c->setTitle(lst[1].remove("(Y)"));
        c->loadData();
    } else if (lst.count() == 3) { // curve with error bars
        QwtErrorPlotCurve *er = (QwtErrorPlotCurve *)c;
        QString xColName = lst[0].remove("(X)");
        QString yColName = lst[1].remove("(Y)");
        QString erColName = lst[2].remove("(xErr)").remove("(yErr)");
        // the same curve is not looked for: its table may be another one
        const QStringList now = c->shownAssociation().split(",");
        const bool same = shown.section(',', 0, 1) == now.mid(0, 2).join(",");
        DataCurve *master_curve = same ? er->masterCurve() : graph->masterCurve(xColName, yColName);
        if (!master_curve)
            return;

        int type = QwtErrorPlotCurve::Vertical;
        if (text.contains("(xErr)"))
            type = QwtErrorPlotCurve::Horizontal;
        er->setDirection(type);
        er->setTitle(erColName);
        if (master_curve != er->masterCurve())
        {
            er->detachFromMasterCurve(); // or it is deleted together with its former curve
            er->setMasterCurve(master_curve);
        } else
            er->loadData();
    } else if (lst.count() == 4) {
        VectorCurve *v = (VectorCurve *)c;
        v->setXColumnName(lst[0].remove("(X)"));
        v->setTitle(lst[1].remove("(Y)"));

        QString xEndCol = lst[2].remove("(X)").remove("(A)");
        QString yEndCol = lst[3].remove("(Y)").remove("(M)");
        if (v->vectorEndXAColName() != xEndCol || v->vectorEndYMColName() != yEndCol)
            v->setVectorEnd(xEndCol, yEndCol);
        else
            v->loadData();
    }
    graph->notifyChanges();
}

QString AssociationsDialog::plotAssociation(const QString &text)
{
    QString s = text;
    QStringList lst = s.split(": ", Qt::SkipEmptyParts);
    QStringList cols = lst[1].split(",", Qt::SkipEmptyParts);

    QString tableName = lst[0];
    s = tableName + "_" + cols[0];
    for (int i = 1; i < (int)cols.count(); i++)
        s += "," + tableName + "_" + cols[i];
    return s;
}

void AssociationsDialog::initTablesList(QList<MyWidget *> *lst, int curve)
{
    tables = lst;
    active_table = 0;

    // the number is the one on the graph, the list has no functions and maps
    curve = qMax(0, int(dataCurvesList.indexOf(curve)));

    associations->setCurrentRow(curve);
}

Table *AssociationsDialog::findTable(int index)
{
    QString text = associations->item(index)->text();
    QStringList lst = text.split(":", Qt::SkipEmptyParts);
    for (int i = 0; i < (int)tables->count(); i++) {
        if (tables->at(i)->objectName() == lst[0])
            return (Table *)tables->at(i);
    }
    return 0;
}

void AssociationsDialog::updateTable(int index)
{
    Table *t = findTable(index);
    if (!t)
        return;

    if (active_table != t) {
        active_table = t;
        tableCaptionLabel->setText(t->name());
        table->clearContents();
        table->setRowCount(t->numCols());

        QStringList colNames = t->colNames();
        const QBrush bgBrush = table->palette().alternateBase();
        for (int i = 0; i < table->rowCount(); i++) {
            QTableWidgetItem *cell = new QTableWidgetItem(colNames[i]);
            cell->setBackground(bgBrush);
            cell->setFlags(Qt::ItemIsEnabled);
            table->setItem(i, 0, cell);
        }

        for (int j = 1; j < table->columnCount(); j++) {
            for (int i = 0; i < table->rowCount(); i++) {
                QTableWidgetItem *cell = new QTableWidgetItem();
                cell->setBackground(bgBrush);
                table->setItem(i, j, cell);

                QCheckBox *cb = new QCheckBox(table);
                cb->installEventFilter(this);
                table->setCellWidget(i, j, cb);
            }
        }
    }
    updateColumnTypes();
}

void AssociationsDialog::updateColumnTypes()
{
    QString text = associations->currentItem()->text();
    QStringList lst = text.split(": ", Qt::SkipEmptyParts);
    QStringList cols = lst[1].split(",", Qt::SkipEmptyParts);

    const int n = (int)cols.count();
    // histograms, pies and boxes have one column, no X
    QString xColName = n > 1 ? cols[0].remove("(X)") : QString();
    QString yColName = n > 1 ? cols[1].remove("(Y)") : cols[0];

    table->setColumnHidden(1, n == 1);
    if (n <= 2) {
        table->hideColumn(3);
        table->hideColumn(4);
    }

    QCheckBox *it = 0;
    for (int i = 0; i < table->rowCount(); i++) {
        it = (QCheckBox *)table->cellWidget(i, 1);
        if (n > 1 && table->item(i, 0)->text() == xColName)
            it->setChecked(true);
        else
            it->setChecked(false);

        it = (QCheckBox *)table->cellWidget(i, 2);
        if (table->item(i, 0)->text() == yColName)
            it->setChecked(true);
        else
            it->setChecked(false);
    }

    bool xerr = false, yerr = false, vectors = false;
    QString errColName, xEndColName, yEndColName;
    if (n > 2) {
        table->showColumn(3);
        table->showColumn(4);

        if (cols[2].contains("(xErr)") || cols[2].contains("(yErr)")) { // if error bars
            table->horizontalHeaderItem(3)->setText(tr("xErr"));
            table->horizontalHeaderItem(4)->setText(tr("yErr"));
        }

        if (cols[2].contains("(xErr)")) {
            xerr = true;
            errColName = cols[2].remove("(xErr)");
        } else if (cols[2].contains("(yErr)")) {
            yerr = true;
            errColName = cols[2].remove("(yErr)");
        } else if (cols.count() > 3 && cols[2].contains("(X)") && cols[3].contains("(Y)")) {
            vectors = true;
            xEndColName = cols[2].remove("(X)");
            yEndColName = cols[3].remove("(Y)");
            table->horizontalHeaderItem(3)->setText(tr("xEnd"));
            table->horizontalHeaderItem(4)->setText(tr("yEnd"));
        } else if (cols.count() > 3 && cols[2].contains("(A)") && cols[3].contains("(M)")) {
            vectors = true;
            xEndColName = cols[2].remove("(A)");
            yEndColName = cols[3].remove("(M)");
            table->horizontalHeaderItem(3)->setText(tr("Angle"));
            table->horizontalHeaderItem(4)->setText(tr("Magn.", "Magnitude, vector length"));
        }
    }

    for (int i = 0; i < table->rowCount(); i++) {
        it = (QCheckBox *)table->cellWidget(i, 3);
        if (xerr || vectors) {
            if (table->item(i, 0)->text() == errColName || table->item(i, 0)->text() == xEndColName)
                it->setChecked(true);
            else
                it->setChecked(false);
        } else
            it->setChecked(false);

        it = (QCheckBox *)table->cellWidget(i, 4);
        if (yerr || vectors) {
            if (table->item(i, 0)->text() == errColName || table->item(i, 0)->text() == yEndColName)
                it->setChecked(true);
            else
                it->setChecked(false);
        } else
            it->setChecked(false);
    }
}

void AssociationsDialog::uncheckCol(int col)
{
    for (int i = 0; i < table->rowCount(); i++) {
        QCheckBox *it = (QCheckBox *)table->cellWidget(i, col);
        if (it)
            it->setChecked(false);
    }
}

void AssociationsDialog::setGraph(Graph *g)
{
    graph = g;
    // the dialog has nothing to work with once the graph is deleted
    connect(g, &QObject::destroyed, this, &QWidget::close);

    for (int i = 0; i < graph->curves(); i++) {
        const QwtPlotItem *it = (QwtPlotItem *)graph->plotItem(i);
        if (!it)
            continue;
        if (it->rtti() != QwtPlotItem::Rtti_PlotCurve)
            continue;

        if (((DataCurve *)it)->type() != Graph::Function) {
            plotAssociationsList << ((DataCurve *)it)->shownAssociation();
            dataCurvesList << i;
        }
    }
    associations->addItems(plotAssociationsList);
    associations->setMaximumHeight((plotAssociationsList.count() + 1)
                                   * associations->visualItemRect(associations->item(0)).height());
}

void AssociationsDialog::updatePlotAssociation(int row, int col)
{
    int index = associations->currentRow();
    QString text = associations->currentItem()->text();
    QStringList lst = text.split(": ", Qt::SkipEmptyParts);
    QStringList cols = lst[1].split(",", Qt::SkipEmptyParts);

    if (col == 1) {
        cols[0] = table->item(row, 0)->text() + "(X)";
        text = lst[0] + ": " + cols.join(",");
    } else if (col == 2) {
        if (cols.count() > 1)
            cols[1] = table->item(row, 0)->text() + "(Y)";
        else
            cols[0] = table->item(row, 0)->text();
        text = lst[0] + ": " + cols.join(",");
    } else if (col == 3) {
        if (text.contains("(A)")) { // vect XYAM curve
            cols[2] = table->item(row, 0)->text() + "(A)";
            text = lst[0] + ": " + cols.join(",");
        } else if (!text.contains("(A)") && text.count("(X)") == 1) {
            cols[2] = table->item(row, 0)->text() + "(xErr)";
            text = lst[0] + ": " + cols.join(",");
            uncheckCol(4);
        } else if (text.count("(X)") == 2) { // vect XYXY curve
            cols[2] = table->item(row, 0)->text() + "(X)";
            text = lst[0] + ": " + cols.join(",");
        }
    } else if (col == 4) {
        if (text.contains("(M)")) { // vect XYAM curve
            cols[3] = table->item(row, 0)->text() + "(M)";
            text = lst[0] + ": " + cols.join(",");
        } else if (!text.contains("(M)") && text.count("(X)") == 1) {
            cols[2] = table->item(row, 0)->text() + "(yErr)";
            text = lst[0] + ": " + cols.join(",");
            uncheckCol(3);
        } else if (text.count("(Y)") == 2) { // vect XYXY curve
            cols[3] = table->item(row, 0)->text() + "(Y)";
            text = lst[0] + ": " + cols.join(",");
        }
    }

    // change associations for error bars depending on the curve "index"
    QString old_as = plotAssociationsList[index];
    for (int i = 0; i < (int)plotAssociationsList.count(); i++) {
        QString as = plotAssociationsList[i];
        if (as.startsWith(old_as + ",") && (as.contains("(xErr)") || as.contains("(yErr)"))) {
            QStringList ls = as.split(",", Qt::SkipEmptyParts);
            as = text + "," + ls[2];
            plotAssociationsList[i] = as;
            associations->item(i)->setText(as);
        }
    }

    plotAssociationsList[index] = text;
    associations->item(index)->setText(text);
}

bool AssociationsDialog::eventFilter(QObject *object, QEvent *e)
{
    QTableWidgetItem *it = (QTableWidgetItem *)object;
    if (!it)
        return false;

    // the space key does what a click does
    if (e->type() == QEvent::MouseButtonPress
        || (e->type() == QEvent::KeyPress && ((QKeyEvent *)e)->key() == Qt::Key_Space)) {
        if (((QCheckBox *)it)->isChecked())
            return true;

        int col = 0, row = 0;
        for (int j = 1; j < table->columnCount(); j++) {
            for (int i = 0; i < table->rowCount(); i++) {
                QCheckBox *cb = (QCheckBox *)table->cellWidget(i, j);
                if (cb == (QCheckBox *)object) {
                    row = i;
                    col = j;
                    break;
                }
            }
        }

        uncheckCol(col);
        ((QCheckBox *)it)->setChecked(true);

        updatePlotAssociation(row, col);
        return true;
    } else if (e->type() == QEvent::MouseButtonDblClick)
        return true;
    else
        return false;
}

AssociationsDialog::~AssociationsDialog()
{
    delete tables;
}
