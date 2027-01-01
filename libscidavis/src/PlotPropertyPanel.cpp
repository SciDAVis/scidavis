/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "PlotPropertyPanel.h"
#include "Graph.h"
#include "MultiLayer.h"
#include "Plot.h"
#include "QwtCompat.h"

#include <QCheckBox>
#include <QColorDialog>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QGroupBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QScrollArea>
#include <QToolButton>
#include <QVBoxLayout>

#include <qwt_plot_curve.h>
#include <qwt_scale_div.h>

PlotPropertyPanel::PlotPropertyPanel(QWidget *parent) : QWidget(parent)
{
    setObjectName("PlotPropertyPanel");
    d_none = new QLabel(tr("Open a graph to see its properties here."), this);
    d_none->setWordWrap(true);
    d_body = new QWidget(this);

    d_title = new QLineEdit(d_body);
    d_title->setObjectName("plotTitle");

    d_curve = new QComboBox(d_body);
    d_curve->setObjectName("curve");
    d_curve->setMinimumContentsLength(10);
    d_curve->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    d_visible = new QCheckBox(tr("Show the curve"), d_body);
    d_lineStyle = new QComboBox(d_body);
    d_lineStyle->setObjectName("lineStyle");
    d_lineStyle->addItem(tr("No line"), int(Qt::NoPen));
    d_lineStyle->addItem(tr("Solid"), int(Qt::SolidLine));
    d_lineStyle->addItem(tr("Dashed"), int(Qt::DashLine));
    d_lineStyle->addItem(tr("Dotted"), int(Qt::DotLine));
    d_lineStyle->addItem(tr("Dash-dot"), int(Qt::DashDotLine));
    d_lineStyle->addItem(tr("Dash-dot-dot"), int(Qt::DashDotDotLine));
    d_width = new QDoubleSpinBox(d_body);
    d_width->setObjectName("lineWidth");
    d_width->setRange(0, 30);
    d_width->setSingleStep(0.5);
    d_width->setDecimals(1);
    d_lineColor = new QToolButton(d_body);
    d_lineColor->setObjectName("lineColor");
    d_symbol = new QComboBox(d_body);
    d_symbol->setObjectName("symbol");
    d_symbol->addItem(tr("No symbol"), int(QwtSymbol::NoSymbol));
    d_symbol->addItem(tr("Circle"), int(QwtSymbol::Ellipse));
    d_symbol->addItem(tr("Square"), int(QwtSymbol::Rect));
    d_symbol->addItem(tr("Diamond"), int(QwtSymbol::Diamond));
    d_symbol->addItem(tr("Triangle up"), int(QwtSymbol::UTriangle));
    d_symbol->addItem(tr("Triangle down"), int(QwtSymbol::DTriangle));
    d_symbol->addItem(tr("Triangle left"), int(QwtSymbol::LTriangle));
    d_symbol->addItem(tr("Triangle right"), int(QwtSymbol::RTriangle));
    d_symbol->addItem(tr("Plus"), int(QwtSymbol::Cross));
    d_symbol->addItem(tr("Cross"), int(QwtSymbol::XCross));
    d_symbol->addItem(tr("Star"), int(QwtSymbol::Star1));
    d_symbol->addItem(tr("Hexagon"), int(QwtSymbol::Hexagon));
    d_symbolSize = new QSpinBox(d_body);
    d_symbolSize->setObjectName("symbolSize");
    d_symbolSize->setRange(1, 100);
    d_symbolColor = new QToolButton(d_body);
    d_symbolColor->setObjectName("symbolColor");

    auto *curveBox = new QGroupBox(tr("Curve"), d_body);
    auto *cf = new QFormLayout(curveBox);
    cf->addRow(d_curve);
    cf->addRow(d_visible);
    cf->addRow(tr("Line"), d_lineStyle);
    cf->addRow(tr("Width"), d_width);
    cf->addRow(tr("Line color"), d_lineColor);
    cf->addRow(tr("Symbol"), d_symbol);
    cf->addRow(tr("Size"), d_symbolSize);
    cf->addRow(tr("Symbol color"), d_symbolColor);

    d_axis = new QComboBox(d_body);
    d_axis->setObjectName("axis");
    d_axis->addItem(tr("Bottom (X)"), int(QwtPlot::xBottom));
    d_axis->addItem(tr("Left (Y)"), int(QwtPlot::yLeft));
    d_axis->addItem(tr("Top"), int(QwtPlot::xTop));
    d_axis->addItem(tr("Right"), int(QwtPlot::yRight));
    d_axisTitle = new QLineEdit(d_body);
    d_axisTitle->setObjectName("axisTitle");
    d_from = new QLineEdit(d_body);
    d_from->setObjectName("axisFrom");
    d_to = new QLineEdit(d_body);
    d_to->setObjectName("axisTo");
    d_log = new QCheckBox(tr("Logarithmic scale"), d_body);
    d_log->setObjectName("axisLog");
    auto *autoScale = new QPushButton(tr("Fit all axes to the data"), d_body);
    autoScale->setObjectName("autoScale");

    auto *axisBox = new QGroupBox(tr("Axis"), d_body);
    auto *af = new QFormLayout(axisBox);
    af->addRow(d_axis);
    af->addRow(tr("Title"), d_axisTitle);
    af->addRow(tr("From"), d_from);
    af->addRow(tr("To"), d_to);
    af->addRow(d_log);
    af->addRow(autoScale);

    auto *all = new QPushButton(tr("All properties..."), d_body);

    auto *bl = new QVBoxLayout(d_body);
    auto *tf = new QFormLayout();
    tf->addRow(tr("Title"), d_title);
    bl->addLayout(tf);
    bl->addWidget(curveBox);
    bl->addWidget(axisBox);
    bl->addWidget(all);
    bl->addStretch();

    auto *scroll = new QScrollArea(this);
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    scroll->setWidget(d_body);
    d_body = scroll;
    auto *l = new QVBoxLayout(this);
    l->setContentsMargins(4, 4, 4, 4);
    l->addWidget(d_none);
    l->addWidget(scroll, 1);

    connect(d_curve, &QComboBox::currentIndexChanged, this, &PlotPropertyPanel::readCurve);
    connect(d_axis, &QComboBox::currentIndexChanged, this, &PlotPropertyPanel::readAxis);
    connect(d_lineStyle, &QComboBox::activated, this, &PlotPropertyPanel::applyCurve);
    connect(d_symbol, &QComboBox::activated, this, &PlotPropertyPanel::applyCurve);
    connect(d_width, &QDoubleSpinBox::valueChanged, this, &PlotPropertyPanel::applyCurve);
    connect(d_symbolSize, &QSpinBox::valueChanged, this, &PlotPropertyPanel::applyCurve);
    connect(d_lineColor, &QToolButton::clicked, this, [this]() { pickColor(d_lineColor); });
    connect(d_symbolColor, &QToolButton::clicked, this, [this]() { pickColor(d_symbolColor); });
    connect(d_visible, &QCheckBox::toggled, this, [this](bool on) {
        if (d_loading || !graph())
            return;
        d_applying = true;
        graph()->showCurve(d_curve->currentIndex(), on);
        graph()->replot();
        graph()->notifyChanges();
        d_applying = false;
    });
    connect(d_title, &QLineEdit::editingFinished, this, [this]() {
        if (Graph *g = graph())
            if (g->plotWidget()->title().text() != d_title->text()) {
                g->setTitle(d_title->text());
                g->replot();
                g->notifyChanges();
            }
    });
    connect(d_axisTitle, &QLineEdit::editingFinished, this, [this]() {
        Graph *g = graph();
        const int a = d_axis->currentData().toInt();
        if (g && g->axisTitle(a) != d_axisTitle->text())
            g->setAxisTitle(a, d_axisTitle->text());
    });
    connect(d_from, &QLineEdit::editingFinished, this, &PlotPropertyPanel::applyRange);
    connect(d_to, &QLineEdit::editingFinished, this, &PlotPropertyPanel::applyRange);
    connect(d_log, &QCheckBox::toggled, this, &PlotPropertyPanel::applyRange);
    connect(autoScale, &QPushButton::clicked, this, [this]() {
        if (Graph *g = graph()) {
            g->setAutoScale();
            g->notifyChanges();
            readAxis();
        }
    });
    connect(all, &QPushButton::clicked, this, &PlotPropertyPanel::allPropertiesRequested);
    setPlot(nullptr);
}

Graph *PlotPropertyPanel::graph() const
{
    return d_plot ? d_plot->activeGraph() : nullptr;
}

void PlotPropertyPanel::setPlot(MultiLayer *m)
{
    d_plot = m;
    refresh();
}

void PlotPropertyPanel::refresh()
{
    if (d_applying)
        return;
    Graph *g = graph();
    if (d_connected != g) {
        if (d_connected)
            disconnect(d_connected, nullptr, this, nullptr);
        d_connected = g;
        if (g)
            connect(g, &Graph::modifiedGraph, this, &PlotPropertyPanel::refresh, Qt::QueuedConnection);
    }
    const bool usable = g && !g->isPiePlot();
    d_none->setVisible(!usable);
    d_body->setVisible(usable);
    if (!usable)
        return;
    d_loading = true;
    if (!d_title->hasFocus())
        d_title->setText(g->plotWidget()->title().text());
    const int current = d_curve->currentIndex();
    d_curve->clear();
    for (int i = 0; i < g->curves(); ++i)
        d_curve->addItem(g->curve(i) ? g->curve(i)->title().text() : QString::number(i + 1));
    d_curve->setCurrentIndex(qBound(0, current, qMax(0, g->curves() - 1)));
    d_loading = false;
    readCurve();
    readAxis();
}

void PlotPropertyPanel::readCurve()
{
    if (d_loading)
        return;
    Graph *g = graph();
    QwtPlotCurve *c = g ? g->curve(d_curve->currentIndex()) : nullptr;
    for (QWidget *w : std::initializer_list<QWidget *> { d_visible, d_lineStyle, d_width, d_lineColor, d_symbol,
                                                         d_symbolSize, d_symbolColor })
        w->setEnabled(c != nullptr);
    if (!c)
        return;
    d_loading = true;
    const bool line = c->style() != QwtPlotCurve::NoCurve;
    d_visible->setChecked(c->isVisible());
    d_lineStyle->setCurrentIndex(line ? d_lineStyle->findData(int(c->pen().style())) : 0);
    d_width->setValue(c->pen().widthF());
    setButtonColor(d_lineColor, c->pen().color());
    const Symbol s = curveSymbol(c);
    d_symbol->setCurrentIndex(d_symbol->findData(int(s.style())));
    d_symbolSize->setValue(qMax(1, s.size().width()));
    setButtonColor(d_symbolColor, s.brush().style() == Qt::NoBrush ? s.pen().color() : s.brush().color());
    d_loading = false;
}

void PlotPropertyPanel::applyCurve()
{
    Graph *g = graph();
    QwtPlotCurve *c = g ? g->curve(d_curve->currentIndex()) : nullptr;
    if (d_loading || !c)
        return;
    d_applying = true;
    const int style = d_lineStyle->currentIndex() < 0 ? int(c->pen().style()) : d_lineStyle->currentData().toInt();
    if (style == Qt::NoPen)
        c->setStyle(QwtPlotCurve::NoCurve);
    else {
        if (c->style() == QwtPlotCurve::NoCurve)
            c->setStyle(QwtPlotCurve::Lines);
        QPen p = c->pen();
        p.setStyle(Qt::PenStyle(style));
        p.setWidthF(d_width->value());
        p.setColor(d_lineColor->property("color").value<QColor>());
        c->setPen(p);
    }
    Symbol s = curveSymbol(c);
    if (d_symbol->currentIndex() >= 0) {
        const auto newStyle = QwtSymbol::Style(d_symbol->currentData().toInt());
        const bool fresh = s.style() == QwtSymbol::NoSymbol && newStyle != QwtSymbol::NoSymbol;
        s.setStyle(newStyle);
        if (fresh)
            s.setBrush(QBrush(c->pen().color()));
    }
    s.setSize(QSize(d_symbolSize->value(), d_symbolSize->value()));
    const QColor col = d_symbolColor->property("color").value<QColor>();
    QPen sp = s.pen();
    sp.setColor(col);
    s.setPen(sp);
    if (s.brush().style() != Qt::NoBrush) {
        QBrush b = s.brush();
        b.setColor(col);
        s.setBrush(b);
    }
    c->setSymbol(s.clone());
    g->replot();
    g->updatePlot();
    g->notifyChanges();
    d_applying = false;
}

void PlotPropertyPanel::pickColor(QToolButton *b)
{
    const QColor c = QColorDialog::getColor(b->property("color").value<QColor>(), this);
    if (!c.isValid())
        return;
    setButtonColor(b, c);
    applyCurve();
}

void PlotPropertyPanel::setButtonColor(QToolButton *b, const QColor &c)
{
    b->setProperty("color", c);
    QPixmap p(40, 14);
    p.fill(c);
    b->setIconSize(p.size());
    b->setIcon(QIcon(p));
    b->setToolTip(c.name());
}

void PlotPropertyPanel::readAxis()
{
    Graph *g = graph();
    if (d_loading || !g)
        return;
    d_loading = true;
    const int a = d_axis->currentData().toInt();
    const QwtScaleDiv &div = g->plotWidget()->axisScaleDiv(a);
    if (!d_axisTitle->hasFocus())
        d_axisTitle->setText(g->axisTitle(a));
    d_from->setText(QString::number(div.lowerBound(), 'g', 8));
    d_to->setText(QString::number(div.upperBound(), 'g', 8));
    d_log->setChecked(isLogEngine(g->plotWidget()->axisScaleEngine(a)));
    d_loading = false;
}

void PlotPropertyPanel::applyRange()
{
    Graph *g = graph();
    if (d_loading || !g)
        return;
    const int a = d_axis->currentData().toInt();
    const QwtScaleDiv div = g->plotWidget()->axisScaleDiv(a);
    const bool wasLog = isLogEngine(g->plotWidget()->axisScaleEngine(a));
    bool ok1, ok2;
    double from = QString(d_from->text()).replace(',', '.').toDouble(&ok1);
    double to = QString(d_to->text()).replace(',', '.').toDouble(&ok2);
    const bool same = d_from->text() == QString::number(div.lowerBound(), 'g', 8)
            && d_to->text() == QString::number(div.upperBound(), 'g', 8) && wasLog == d_log->isChecked();
    if (same)
        return;
    if (ok1 && ok2 && d_log->isChecked() && !wasLog && to > 0 && from <= 0) {
        // the axis started at zero or below: begin with the smallest positive value of the data
        from = to / 1000;
        for (int i = 0; i < g->curves(); ++i)
            if (QwtPlotCurve *c = g->curve(i))
                if (c->xAxis() == a || c->yAxis() == a)
                    for (int k = 0; k < int(c->dataSize()); ++k) {
                        const double v = c->xAxis() == a ? c->sample(k).x() : c->sample(k).y();
                        if (v > 0 && v < from)
                            from = v;
                    }
    }
    if (!ok1 || !ok2 || from == to || (d_log->isChecked() && (from <= 0 || to <= 0))) {
        readAxis(); // not a range: show the real one again
        return;
    }
    d_applying = true;
    g->setScale(a, qMin(from, to), qMax(from, to), 0.0, 5, 5, d_log->isChecked() ? 1 : 0, from > to);
    g->replot();
    g->notifyChanges();
    d_applying = false;
    readAxis();
}
