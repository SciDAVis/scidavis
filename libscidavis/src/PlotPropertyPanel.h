/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef PLOTPROPERTYPANEL_H
#define PLOTPROPERTYPANEL_H

#include <QPointer>
#include <QWidget>

class Graph;
class MultiLayer;
class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QSpinBox;
class QToolButton;

//! Side panel with the main properties of the active graph layer; every change is applied at once
class PlotPropertyPanel : public QWidget
{
    Q_OBJECT
public:
    explicit PlotPropertyPanel(QWidget *parent = nullptr);
    //! the graph window to show (null: nothing to edit)
    void setPlot(MultiLayer *m);

public Q_SLOTS:
    void refresh();

Q_SIGNALS:
    void allPropertiesRequested();

private:
    Graph *graph() const;
    void readCurve();
    void readAxis();
    void applyCurve();
    void applyRange();
    void pickColor(QToolButton *b);
    void setButtonColor(QToolButton *b, const QColor &c);

    QPointer<MultiLayer> d_plot;
    QPointer<Graph> d_connected;
    bool d_loading = false, d_applying = false;
    QLabel *d_none;
    QWidget *d_body;
    QComboBox *d_curve, *d_lineStyle, *d_symbol, *d_axis;
    QToolButton *d_lineColor, *d_symbolColor;
    QDoubleSpinBox *d_width;
    QSpinBox *d_symbolSize;
    QCheckBox *d_visible, *d_log;
    QLineEdit *d_title, *d_axisTitle, *d_from, *d_to;
};

#endif
