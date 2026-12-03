#include "ApplicationWindowTest.h"
#include "Graph3D.h"
#include "Matrix.h"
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

class ApplicationWindow3DTest : public ApplicationWindowTest
{
protected:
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
    unsigned prev = numWarnings;
    add3DData();
    EXPECT_EQ(prev + 1, numWarnings);
    EXPECT_EQ(0, countOf<Graph3D>(*this));
}

TEST_F(ApplicationWindow3DTest, add3DMatrixPlotWithoutMatricesWarns)
{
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
