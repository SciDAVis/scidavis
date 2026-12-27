/***************************************************************************
    File                 : PolynomFitDialog.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Fit polynomial dialog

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
#include "PolynomFitDialog.h"
#include "Graph.h"
#include "ColorButton.h"
#include "ApplicationWindow.h"
#include "PolynomialFit.h"

#include <QSpinBox>
#include <QCheckBox>
#include <QMessageBox>
#include <QLayout>
#include <QGroupBox>
#include <QPushButton>
#include <QLabel>
#include <QLineEdit>
#include <QComboBox>

PolynomFitDialog::PolynomFitDialog(QWidget *parent, Qt::WindowFlags fl) : QDialog(parent, fl)
{
    setWindowTitle(tr("Polynomial Fit Options"));
    setSizeGripEnabled(true);

    QGroupBox *gb1 = new QGroupBox();
    QGridLayout *gl1 = new QGridLayout(gb1);
    gl1->addWidget(new QLabel(tr("Polynomial Fit of")), 0, 0);

    boxName = new QComboBox();
    gl1->addWidget(boxName, 0, 1);

    gl1->addWidget(new QLabel(tr("Order (1 - 9, 1 = linear)")), 1, 0);
    boxOrder = new QSpinBox();
    boxOrder->setRange(1, 9);
    boxOrder->setValue(2);
    gl1->addWidget(boxOrder, 1, 1);

    gl1->addWidget(new QLabel(tr("Fit curve Xmin")), 2, 0);
    boxStart = new QLineEdit(tr("0"));
    gl1->addWidget(boxStart, 2, 1);

    gl1->addWidget(new QLabel(tr("Fit curve Xmax")), 3, 0);
    boxEnd = new QLineEdit();
    gl1->addWidget(boxEnd, 3, 1);

    gl1->addWidget(new QLabel(tr("Color")), 4, 0);
    btnColor = new ColorButton();
    btnColor->setColor(QColor(Qt::red));
    gl1->addWidget(btnColor, 4, 1);

    boxShowFormula = new QCheckBox(tr("Show Formula on Graph?"));
    boxShowFormula->setChecked(false);
    gl1->addWidget(boxShowFormula, 5, 1);
    gl1->setRowStretch(6, 1);

    buttonFit = new QPushButton(tr("&Fit"));
    buttonFit->setDefault(true);

    buttonCancel = new QPushButton(tr("&Close"));

    QVBoxLayout *vl = new QVBoxLayout();
    vl->addWidget(buttonFit);
    vl->addWidget(buttonCancel);
    vl->addStretch();

    QHBoxLayout *hlayout = new QHBoxLayout(this);
    hlayout->addWidget(gb1);
    hlayout->addLayout(vl);

    connect(buttonFit, SIGNAL(clicked()), this, SLOT(fit()));
    connect(buttonCancel, SIGNAL(clicked()), this, SLOT(reject()));
    connect(boxName, SIGNAL(textActivated(const QString &)), this,
            SLOT(activateCurve(const QString &)));
}

void PolynomFitDialog::fit()
{
    QString curveName = boxName->currentText();
    QStringList curvesList = graph->analysableCurvesList();
    if (!curvesList.contains(curveName)) {
        QMessageBox::critical(this, tr("Warning"),
                              tr("The curve <b> %1 </b> doesn't exist anymore! Operation aborted!")
                                      .arg(curveName));
        boxName->clear();
        boxName->addItems(curvesList);
        return;
    }

    ApplicationWindow *app = (ApplicationWindow *)this->parent();
    PolynomialFit *fitter =
            new PolynomialFit(app, graph, boxOrder->value(), boxShowFormula->isChecked());
    if (fitter->setDataFromCurve(curveName, boxStart->text().toDouble(),
                                 boxEnd->text().toDouble())) {
        fitter->setColor(btnColor->color());
        fitter->scaleErrors(app->fit_scale_errors);
        fitter->setOutputPrecision(app->fit_output_precision);
        fitter->generateFunction(app->generateUniformFitPoints, app->fitPoints);
        fitter->fit();
        delete fitter;
    }
}

void PolynomFitDialog::setGraph(Graph *g)
{
    graph = g;
    boxName->addItems(g->analysableCurvesList());

    QString selectedCurve = g->selectedCurveTitle();
    if (!selectedCurve.isEmpty()) {
        int index = boxName->findText(selectedCurve);
        boxName->setCurrentIndex(index);
    }
    activateCurve(boxName->currentText());

    connect(graph, SIGNAL(closedGraph()), this, SLOT(close()));
    connect(graph, SIGNAL(dataRangeChanged()), this, SLOT(changeDataRange()));
}

void PolynomFitDialog::activateCurve(const QString &curveName)
{
    double start, end;
    graph->range(graph->curveIndex(curveName), start, end);

    boxStart->setText(QString::number(start, 'g', QLocale::FloatingPointShortest));
    boxEnd->setText(QString::number(end, 'g', QLocale::FloatingPointShortest));
}

void PolynomFitDialog::changeDataRange()
{
    double start = graph->selectedXStartValue();
    double end = graph->selectedXEndValue();
    boxStart->setText(QString::number(qMin(start, end), 'g', 15));
    boxEnd->setText(QString::number(qMax(start, end), 'g', 15));
}
