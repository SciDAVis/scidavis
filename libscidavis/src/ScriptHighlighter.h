/***************************************************************************
    File                 : ScriptHighlighter.h
    Description          : Syntax highlighting for the script editor (Python / muParser)
 ***************************************************************************/
#ifndef SCRIPTHIGHLIGHTER_H
#define SCRIPTHIGHLIGHTER_H

#include <QSyntaxHighlighter>
#include <QRegularExpression>
#include <QVector>

//! Colours the code of a ScriptEdit; the palette follows the light/dark theme of the editor.
class ScriptHighlighter : public QSyntaxHighlighter
{
public:
    explicit ScriptHighlighter(QTextDocument *doc);
    //! "Python" gets keywords, comments, strings, decorators; anything else (muParser) only
    //! numbers, strings and function names.
    void setLanguage(const QString &lang);
    //! Recompute syntax colours when the application switches between light and dark themes.
    void refreshTheme();
    //! True for a line that starts a cell: "# %%" with an optional title (as in Spyder / VS Code).
    static bool isCellMarker(const QString &line);

protected:
    void highlightBlock(const QString &text) override;

private:
    struct Rule {
        QRegularExpression re;
        QTextCharFormat fmt;
    };
    void rebuild();
    bool d_python = false;
    bool d_dark = false;
    QVector<Rule> d_rules;
    QTextCharFormat d_string_fmt, d_comment_fmt;
};

#endif
