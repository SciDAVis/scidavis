#include "ApplicationWindowTest.h"
#include "Graph3D.h"
#include "Matrix.h"
#include "MultiLayer.h"
#include "Spectrogram.h"
#include <QApplication>
#include <QDialog>
#include <QOpenGLContext>
#include <QOffscreenSurface>
#include <stdexcept>
#include "Table.h"

#include "utils.h"

namespace
{
template <class T> int countOf(ApplicationWindow &app)
{
    int n = 0;
    for (auto i : app.windowsList())
        if (dynamic_cast<T *>(i))
            n++;
    return n;
}
}

// test/main.cpp can only replace the QMessageBox static methods (to count warnings and turn
// critical errors into exceptions) on non-Windows platforms. On Windows the real, modal message
// box would be shown and block the test, so skip tests that rely on a message box being raised.
#ifdef _WIN32
#define SKIP_IF_NO_MESSAGEBOX_STUB() \
    GTEST_SKIP() << "QMessageBox is not stubbed on Windows; it would block"
#else
#define SKIP_IF_NO_MESSAGEBOX_STUB() (void)0
#endif

class ApplicationWindow3DTest : public ApplicationWindowTest
{
protected:
    /// Qwt3D calls OpenGL directly, which segfaults on macOS when no
    /// context can be made current (eg CI VMs without a GPU). Linux's
    /// libGL tolerates this, so only probe on macOS.
    void SetUp() override
    {
#ifdef Q_OS_MACOS
        QOpenGLContext ctx;
        QOffscreenSurface surf;
        surf.create();
        if (!ctx.create() || !surf.isValid() || !ctx.makeCurrent(&surf)) {
            GTEST_SKIP() << "No usable OpenGL context available";
        }
        ctx.doneCurrent();
#endif
        ApplicationWindowTest::SetUp();
    }

    /// table "t3d" with X, Y and Z columns filled with a smooth surface
    Table *makeXYZTable()
    {
        auto t = newTable("t3d", 10, 3);
        t->setColName(0, "x");
        t->setColName(1, "y");
        t->setColName(2, "z");
        t->setColPlotDesignation(0, SciDAVis::X);
        t->setColPlotDesignation(1, SciDAVis::Y);
        t->setColPlotDesignation(2, SciDAVis::Z);
        for (int r = 0; r < 10; ++r) {
            t->column(0)->setValueAt(r, r);
            t->column(1)->setValueAt(r, r * 0.5);
            t->column(2)->setValueAt(r, r * r);
        }
        return t;
    }

    Matrix *makeMatrix(const QString &name = "m3d")
    {
        auto m = newMatrix(name, 5, 5);
        for (int i = 0; i < 5; ++i)
            for (int j = 0; j < 5; ++j)
                m->setCell(i, j, i * j);
        return m;
    }
};

TEST_F(ApplicationWindow3DTest, newPlot3DEmpty)
{
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    EXPECT_EQ(1, countOf<Graph3D>(*this));
    EXPECT_FALSE(p->hasData());
    EXPECT_TRUE(p->name().startsWith("Graph"));
    p->askOnCloseEvent(false);
    closeWindow(p);
    EXPECT_EQ(0, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, newPlot3DFormula)
{
    auto p = newPlot3D("sin(x*y)", -2, 2, -2, 2, -1, 1);
    ASSERT_TRUE(p);
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("sin(x*y)"), p->formula());
    EXPECT_EQ(1, countOf<Graph3D>(*this));

    // named variant
    auto q = newPlot3D("namedSurface", "x+y", -1, 1, -1, 1, -2, 2);
    ASSERT_TRUE(q);
    EXPECT_EQ(QString("namedSurface"), q->name());
    EXPECT_TRUE(q->hasData());
    EXPECT_EQ(2, countOf<Graph3D>(*this));

    // a name already in use is replaced by a unique one
    auto r = newPlot3D("namedSurface", "x*y", -1, 1, -1, 1, -1, 1);
    ASSERT_TRUE(r);
    EXPECT_NE(QString("namedSurface"), r->name());
    EXPECT_EQ(3, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, dataPlot3DFromColumn)
{
    auto t = makeXYZTable();
    auto p = dataPlot3D(t, "y");
    ASSERT_TRUE(p);
    EXPECT_TRUE(p->hasData());
    EXPECT_TRUE(p->formula().contains("(X)"));
    EXPECT_TRUE(p->formula().contains("y(Y)"));
    EXPECT_EQ(1, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, dataPlotXYZFromTable)
{
    auto t = makeXYZTable();
    auto p = dataPlotXYZ(t, "z", Graph3D::Scatter);
    ASSERT_TRUE(p);
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("t3d_x(X),t3d_y(Y),t3d_z(Z)"), p->formula());
    EXPECT_EQ(1, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, dataPlot3DFromFormula)
{
    makeXYZTable();
    auto p = dataPlot3D("dp3d", "t3d_x(X),y(Y)", 0, 9, 0, 5, 0, 81);
    ASSERT_TRUE(p);
    EXPECT_EQ(QString("dp3d"), p->name());
    EXPECT_TRUE(p->hasData());

    // unknown table gives no plot
    EXPECT_FALSE(dataPlot3D("none", "nosuchtable_x(X),y(Y)", 0, 1, 0, 1, 0, 1));
}

TEST_F(ApplicationWindow3DTest, dataPlotXYZFromFormula)
{
    makeXYZTable();
    auto p = dataPlotXYZ("xyzPlot", "t3d_x(X),y(Y),z(Z)", 0, 9, 0, 5, 0, 81);
    ASSERT_TRUE(p);
    EXPECT_EQ(QString("xyzPlot"), p->name());
    EXPECT_TRUE(p->hasData());

    EXPECT_FALSE(dataPlotXYZ("none", "nosuchtable_x(X),y(Y),z(Z)", 0, 1, 0, 1, 0, 1));
}

TEST_F(ApplicationWindow3DTest, openMatrixPlot3D)
{
    makeMatrix("m3d");
    auto p = openMatrixPlot3D("matPlot", "matrix<m3d>", 0, 4, 0, 4, 0, 16);
    ASSERT_TRUE(p);
    EXPECT_EQ(QString("matPlot"), p->name());
    EXPECT_EQ(matrix("m3d"), p->matrix());

    EXPECT_FALSE(openMatrixPlot3D("x", "matrix<nonexistent>", 0, 1, 0, 1, 0, 1));
}

TEST_F(ApplicationWindow3DTest, add3DDataWithoutTablesWarns)
{
    SKIP_IF_NO_MESSAGEBOX_STUB();
    unsigned prev = numWarnings;
    add3DData();
    EXPECT_EQ(prev + 1, numWarnings);
    EXPECT_EQ(0, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, add3DMatrixPlotWithoutMatricesWarns)
{
    SKIP_IF_NO_MESSAGEBOX_STUB();
    unsigned prev = numWarnings;
    add3DMatrixPlot();
    EXPECT_EQ(prev + 1, numWarnings);
}

TEST_F(ApplicationWindow3DTest, slotsDoNothingWithoutActive3DPlot)
{
    // no Graph3D is active, so these slots must be harmless no-ops
    auto t = makeXYZTable();
    makeMatrix();
    activateSubWindow(t);
    insertNew3DData("t3d_z");
    change3DData("t3d_z");
    insert3DMatrixPlot("m3d");
    change3DMatrix("m3d");
    EXPECT_EQ(0, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, insertNew3DDataIntoActivePlot)
{
    makeXYZTable();
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    EXPECT_FALSE(p->hasData());
    activateSubWindow(p);
    insertNew3DData("missingTable_z");
    EXPECT_FALSE(p->hasData());
    insertNew3DData("t3d_z");
    EXPECT_TRUE(p->hasData());
}

TEST_F(ApplicationWindow3DTest, change3DDataOfActivePlot)
{
    auto t = makeXYZTable();
    auto p = dataPlotXYZ(t, "z", Graph3D::Scatter);
    ASSERT_TRUE(p);
    activateSubWindow(p);
    change3DData("t3d_z");
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("t3d_x(X),t3d_y(Y),t3d_z(Z)"), p->formula());
}

TEST_F(ApplicationWindow3DTest, matrixPlotInsertAndChange)
{
    auto m1 = makeMatrix("m1");
    auto m2 = makeMatrix("m2");
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    activateSubWindow(p);

    insert3DMatrixPlot("m1");
    EXPECT_EQ(m1, p->matrix());

    change3DMatrix("m2");
    EXPECT_EQ(m2, p->matrix());
}

TEST_F(ApplicationWindow3DTest, remove3DMatrixPlotsClearsData)
{
    auto m = makeMatrix("m3d");
    auto p = openMatrixPlot3D("matPlot", "matrix<m3d>", 0, 4, 0, 4, 0, 16);
    ASSERT_TRUE(p);
    EXPECT_EQ(m, p->matrix());
    remove3DMatrixPlots(m);
    EXPECT_FALSE(p->matrix());

    // null argument is ignored
    remove3DMatrixPlots(nullptr);
}

TEST_F(ApplicationWindow3DTest, depending3DPlots)
{
    auto m = makeMatrix("m3d");
    EXPECT_TRUE(depending3DPlots(m).isEmpty());
    auto p = openMatrixPlot3D("matPlot", "matrix<m3d>", 0, 4, 0, 4, 0, 16);
    ASSERT_TRUE(p);
    EXPECT_TRUE(depending3DPlots(m).contains("matPlot"));
}

TEST_F(ApplicationWindow3DTest, plot3DMatrixStyles)
{
    auto m = makeMatrix("m3d");
    for (auto f : { &ApplicationWindow::plot3DWireframe, &ApplicationWindow::plot3DHiddenLine,
                    &ApplicationWindow::plot3DPolygons, &ApplicationWindow::plot3DWireSurface }) {
        int before = countOf<Graph3D>(*this);
        activateSubWindow(m);
        (this->*f)();
        EXPECT_EQ(before + 1, countOf<Graph3D>(*this));
    }

    // no matrix active -> nothing created
    int before = countOf<Graph3D>(*this);
    auto t = newTable("other", 2, 2);
    activateSubWindow(t);
    plot3DWireframe();
    EXPECT_EQ(before, countOf<Graph3D>(*this));
}

// ---- dialog-driven paths. CloseDialog presses Return on any dialog opened within a second, which
// ---- accepts the dialog with its default values.

TEST_F(ApplicationWindow3DTest, add3DDataDialog)
{
    makeXYZTable();
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    activateSubWindow(p);
    EXPECT_FALSE(p->hasData());
    {
        CloseDialog cd;
        add3DData();
    }
    EXPECT_TRUE(p->hasData());
}

TEST_F(ApplicationWindow3DTest, add3DDataWithoutZColumns)
{
    SKIP_IF_NO_MESSAGEBOX_STUB();
    // a table exists, but no column has the Z designation: this raises a (critical) error
    auto t = newTable("noz", 3, 2);
    t->setColPlotDesignation(0, SciDAVis::X);
    t->setColPlotDesignation(1, SciDAVis::Y);
    EXPECT_THROW(add3DData(), std::runtime_error);
}

TEST_F(ApplicationWindow3DTest, change3DDataDialog)
{
    auto t = makeXYZTable();
    auto p = dataPlotXYZ(t, "z", Graph3D::Scatter);
    ASSERT_TRUE(p);
    activateSubWindow(p);
    {
        CloseDialog cd;
        change3DData();
    }
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("t3d_x(X),t3d_y(Y),t3d_z(Z)"), p->formula());
}

TEST_F(ApplicationWindow3DTest, add3DMatrixPlotDialog)
{
    auto m = makeMatrix("m3d");
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    activateSubWindow(p);
    EXPECT_FALSE(p->matrix());
    {
        CloseDialog cd;
        add3DMatrixPlot();
    }
    EXPECT_EQ(m, p->matrix());
}

TEST_F(ApplicationWindow3DTest, change3DMatrixDialog)
{
    auto m1 = makeMatrix("m1");
    makeMatrix("m2");
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    activateSubWindow(p);
    insert3DMatrixPlot("m1");
    ASSERT_EQ(m1, p->matrix());
    {
        // the dialog preselects the plot's current matrix, so accepting keeps it
        CloseDialog cd;
        change3DMatrix();
    }
    EXPECT_EQ(m1, p->matrix());
}

TEST_F(ApplicationWindow3DTest, newSurfacePlotDialog)
{
    // the dialog needs a function; seed the function history so the default entry is valid
    updateSurfaceFuncList("x*y");
    EXPECT_EQ(0, countOf<Graph3D>(*this));
    {
        CloseDialog cd;
        newSurfacePlot();
    }
    ASSERT_EQ(1, countOf<Graph3D>(*this));
    for (auto i : windowsList())
        if (auto p = dynamic_cast<Graph3D *>(i)) {
            EXPECT_TRUE(p->hasData());
            EXPECT_EQ(QString("x*y"), p->formula());
        }
}

TEST_F(ApplicationWindow3DTest, editSurfacePlotDialog)
{
    // SurfaceDialog::setFunction overwrites the current combo entry, which only exists if the
    // function history is not empty
    updateSurfaceFuncList("x*y");
    auto p = newPlot3D("sin(x*y)", -2, 2, -2, 2, -1, 1);
    ASSERT_TRUE(p);
    activateSubWindow(p);
    {
        CloseDialog cd;
        editSurfacePlot();
    }
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("sin(x*y)"), p->formula());
    EXPECT_EQ(1, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, editSurfacePlotOnPlotWithoutData)
{
    updateSurfaceFuncList("x+y");
    auto p = newPlot3D();
    ASSERT_TRUE(p);
    activateSubWindow(p);
    {
        CloseDialog cd;
        editSurfacePlot();
    }
    EXPECT_TRUE(p->hasData());
    EXPECT_EQ(QString("x+y"), p->formula());
}

TEST_F(ApplicationWindow3DTest, editSurfacePlotNoActive3DPlot)
{
    // no dialog is opened, so this returns immediately
    auto t = newTable("other", 2, 2);
    activateSubWindow(t);
    editSurfacePlot();
    EXPECT_EQ(0, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, updateMatrixPlotsRefreshes3DPlot)
{
    auto m = makeMatrix("m3d");
    auto p = openMatrixPlot3D("matPlot", "matrix<m3d>", 0, 4, 0, 4, 0, 16);
    ASSERT_TRUE(p);
    // the plotted z range follows the matrix values: the maximum is i*j = 16 at (4,4)
    auto zMax = [&]() {
        double lo, hi;
        p->sp->coordinates()->axes[Qwt3D::Z1].limits(lo, hi);
        return hi;
    };
    EXPECT_DOUBLE_EQ(16, zMax());
    m->setCell(2, 2, 100);
    updateMatrixPlots(m);
    EXPECT_EQ(m, p->matrix());
    EXPECT_TRUE(p->hasData());
    // the new value at (2,2) is now the plotted maximum
    EXPECT_DOUBLE_EQ(100, zMax());
    // null argument is ignored
    updateMatrixPlots(nullptr);
}

TEST_F(ApplicationWindow3DTest, matrixSpectrogramUpdateAndRemove)
{
    auto m = makeMatrix("m3d");
    auto ml = plotSpectrogram(m, Graph::ColorMap);
    ASSERT_TRUE(ml);
    ASSERT_EQ(1, ml->layers());
    auto g = ml->layer(1);
    ASSERT_TRUE(g);
    EXPECT_EQ(1, g->curves());
    auto sg = dynamic_cast<Spectrogram *>(g->plotItem(0));
    ASSERT_TRUE(sg);
    EXPECT_EQ(m, sg->matrix());
    EXPECT_DOUBLE_EQ(16, sg->data().range().maxValue());

    // updating must keep the spectrogram, and refresh its data
    m->setCell(1, 1, 50);
    updateMatrixPlots(m);
    EXPECT_EQ(1, g->curves());
    EXPECT_DOUBLE_EQ(50, sg->data().range().maxValue());

    // removing the matrix's 3D plots also removes its spectrograms from 2D layers
    remove3DMatrixPlots(m);
    EXPECT_EQ(0, g->curves());
}
