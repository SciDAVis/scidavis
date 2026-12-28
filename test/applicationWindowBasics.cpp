#include "ApplicationWindowTest.h"
#include "Folder.h"
#include "Matrix.h"
#include "MultiLayer.h"
#include "Table.h"

#include "utils.h"

TEST_F(ApplicationWindowTest, newTableAndLookup)
{
    auto t = newTable("lookupTable", 5, 3);
    ASSERT_TRUE(t);
    EXPECT_EQ(5, t->numRows());
    EXPECT_EQ(3, t->numCols());
    EXPECT_EQ(t, table("lookupTable"));
    // column-style names ("table_col") resolve to the table
    EXPECT_EQ(t, table("lookupTable_1"));
    EXPECT_FALSE(table("noSuchTable"));
}

TEST_F(ApplicationWindowTest, newMatrixAndLookup)
{
    auto m = newMatrix("lookupMatrix", 4, 6);
    ASSERT_TRUE(m);
    EXPECT_EQ(4, m->numRows());
    EXPECT_EQ(6, m->numCols());
    EXPECT_EQ(m, matrix("lookupMatrix"));
    EXPECT_FALSE(matrix("noSuchMatrix"));
}

TEST_F(ApplicationWindowTest, windowsListTracksCreateAndClose)
{
    auto countOf = [&](MyWidget *w) {
        int n = 0;
        for (auto i : windowsList())
            if (i == w)
                n++;
        return n;
    };

    auto t = newTable("closeMe", 2, 2);
    ASSERT_TRUE(t);
    EXPECT_EQ(1, countOf(t));

    t->askOnCloseEvent(false);
    closeWindow(t);
    for (auto i : windowsList())
        EXPECT_NE(t, i);
}

TEST_F(ApplicationWindowTest, generateUniqueName)
{
    newTable("uniq", 2, 2);
    // incrementing always yields a new name
    QString n1 = generateUniqueName("uniq");
    EXPECT_NE(QString("uniq"), n1);
    EXPECT_TRUE(n1.startsWith("uniq"));

    // non-incrementing: unused base name is returned unchanged
    EXPECT_EQ(QString("unusedName"), generateUniqueName("unusedName", false));
    // a used one gets a suffix
    EXPECT_NE(QString("uniq"), generateUniqueName("uniq", false));

    // the generated name must not collide with an existing window
    auto t = newTable(n1, 2, 2);
    ASSERT_TRUE(t);
    EXPECT_NE(n1, generateUniqueName("uniq"));
}

TEST_F(ApplicationWindowTest, newGraph)
{
    auto g = newGraph("myGraph");
    ASSERT_TRUE(g);
    // newGraph uniquifies the caption by always appending a number
    EXPECT_TRUE(g->name().startsWith("myGraph"));
    EXPECT_NE(QString("myGraph"), g->name());
    // a second graph with the same caption gets a different name
    auto g2 = newGraph("myGraph");
    ASSERT_TRUE(g2);
    EXPECT_NE(g->name(), g2->name());
    bool found = false;
    for (auto i : windowsList())
        if (i == g)
            found = true;
    EXPECT_TRUE(found);
}

TEST_F(ApplicationWindowTest, windowsGoInCurrentFolder)
{
    ASSERT_TRUE(currentFolder());
    EXPECT_EQ(projectFolder(), currentFolder());
    auto t = newTable("inFolder", 2, 2);
    ASSERT_TRUE(t);
    EXPECT_EQ(currentFolder(), t->folder());
}
