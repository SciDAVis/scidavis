/***************************************************************************
    File                 : AxesDialog.h
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : General plot options dialog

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
#ifndef AXESDIALOG_H
#define AXESDIALOG_H

#include <QDialog>
#include <QPointer>
#include <QLabel>
#include <QList>
#include <QVector>
#include <QTextEdit>
#include <QTabWidget>
#include "SciDAVisObject.h"
#include "Graph.h"

class QListWidget;
class QListWidgetItem;
class QCheckBox;
class QGroupBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QPushButton;
class QRadioButton;
class QSpinBox;
class QTabWidget;
class QWidget;
#include <QStringList>
class ColorButton;
class TextFormatButtons;

//! General plot options dialog
/**
 * Remark: Don't use this dialog as a non modal dialog!
 */
class AxesDialog : public QDialog // SciDAVisObject<QDialog>
{
    Q_OBJECT

public:
    //! Constructor
    /**
     * \param parent parent widget
     * \param fl window flags
     */
    AxesDialog();
    //! Destructor
    ~AxesDialog() {};

    void setGraph(Graph *g);

    Graph::AxisType currentSelectedAxisType();

protected:
    //! generate UI for the axes page
    void initAxesPage();
    //! generate UI for the scales page
    void initScalesPage();
    //! generate UI for the grid page
    void initGridPage();
    //! generate UI for the general page
    void initFramePage();

    QPushButton *buttonApply;
    QPushButton *buttonOk;
    QPushButton *buttonCancel;
    QTabWidget generalDialog;
    int d_shown_majors = -1; //!< the number of major ticks as shown
    QWidget *scalesPage;
    QLineEdit *boxEnd;
    QLineEdit *boxStart;
    QComboBox *boxScaleType;
    QComboBox *boxMinorValue;
    QLineEdit *boxStep;
    QCheckBox *btnInvert;
    QSpinBox *boxMajorValue;
    QRadioButton *btnStep, *btnMajor;
    QListWidget *axesList;
    QWidget *gridPage;
    QCheckBox *boxMajorGrid;
    QCheckBox *boxMinorGrid;
    QComboBox *boxTypeMajor;
    ColorButton *boxColorMinor;
    ColorButton *boxColorMajor;
    ColorButton *boxCanvasColor;
    QSpinBox *boxWidthMajor;
    QComboBox *boxTypeMinor;
    QSpinBox *boxWidthMinor;
    QCheckBox *boxXLine;
    QCheckBox *boxYLine;
    QListWidget *axesGridList;
    QWidget *axesPage, *frame;
    QListWidget *axesTitlesList;
    QGroupBox *boxShowLabels;
    QCheckBox *boxShowAxis;

    QTextEdit *boxFormula, *boxTitle;
    QSpinBox *boxFrameWidth, *boxPrecision, *boxAngle, *boxBaseline, *boxAxesLinewidth;
    QPushButton *btnAxesFont;
    QCheckBox *boxBackbones, *boxShowFormula;
    ColorButton *boxAxisColor;
    QComboBox *boxMajorTicksType, *boxMinorTicksType, *boxFormat, *boxAxisType, *boxColName;
    QGroupBox *boxFramed;
    QLabel *label1, *label2, *label3, *boxScaleTypeLabel, *minorBoxLabel, *labelTable;
    QSpinBox *boxMajorTicksLength, *boxMinorTicksLength, *boxBorderWidth;
    QComboBox *boxUnit, *boxTableName, *boxGridXAxis, *boxGridYAxis;
    ColorButton *boxFrameColor, *boxAxisNumColor;
    QGroupBox *labelBox;
    QPushButton *buttonLabelFont;
    TextFormatButtons *formatButtons;

public slots:
    void setAxisType(int axis);
    void updateTitleBox(int axis);
    bool updatePlot();
    void updateScale();
    void stepEnabled();
    void stepDisabled();
    void majorGridEnabled(bool on);
    void minorGridEnabled(bool on);
    void showGridOptions(int axis);
    void accept();
    void customAxisFont();
    void showAxis();
    void updateShowBox(int axis);
    void drawFrame(bool framed);

    void pickAxisColor();
    void pickAxisNumColor();
    void updateAxisColor(int);
    int mapToQwtAxisId();
    void updateTickLabelsList(bool);
    void updateMinorTicksList(int scaleType);
    void setTicksType(int);
    void setCurrentScale(int axisPos);

    void updateMajTicksType(int);
    void updateMinTicksType(int);
    void updateGrid();
    void updateFrame(int);
    void setLabelsNumericFormat(int);
    void updateLabelsFormat(int);
    void insertColList(const QStringList &cols);
    void showAxisFormatOptions(int format);
    void setBaselineDist(int);
    void changeBaselineDist(int baseline);
    void changeMinorTicksLength(int minLength);
    void changeMajorTicksLength(int majLength);
    void pickCanvasFrameColor();
    void changeAxesLinewidth(int);
    void drawAxesBackbones(bool);
    void showGeneralPage();
    void showAxesPage();
    void showGridPage();
    void showFormulaBox();
    void showAxisFormula(int axis);

    void customAxisLabelFont();

    //! Shows the dialog as a modal dialog
    /**
     * Show the dialog as a modal dialog and do
     * some initialization.
     */
    int exec();

private slots:
    void pageChanged(int);

protected:
    void showAxis(int, Graph::AxisType, const QString &, bool, int, int, bool, const QColor &, int, int, int,
                  int, const QString &, const QColor &);
    void applyAxis();
    bool hasDates(int axis) const;
    QString limitText(int axis, double value) const;
    bool readLimit(int axis, QLineEdit *box, const QString &shown, double shownValue,
                   const QString &title, double *value);

    //! What updateScale() has shown: a limit or a step that is not changed keeps all its digits.
    QString d_shown_start, d_shown_end, d_shown_step;
    double d_start = 0, d_end = 0, d_step = 0;
    int d_shown_unit = -1;
    Graph::AxisType d_shown_type = Graph::AxisType::Numeric;

    QStringList tickLabelsOn, formatInfo;
    QStringList tablesList;
    QList<int> majTicks, minTicks,  axesBaseline;
    QList<Graph::AxisType> axesType;
    QFont xBottomFont, yLeftFont, xTopFont, yRightFont;
    bool xAxisOn, yAxisOn, topAxisOn, rightAxisOn;
    int xBottomLabelsRotation, xTopLabelsRotation;

    QPointer<Graph> d_graph;
    //! Last selected tab
    QWidget *lastPage;
};

#endif
