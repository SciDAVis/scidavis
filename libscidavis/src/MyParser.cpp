/***************************************************************************
    File                 : MyParser.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Parser class based on muParser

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
#include "MyParser.h"

#include <QCoreApplication>

MyParser::MyParser() : Parser()
{
    DefineConst(_T("pi"), M_PI);
    DefineConst(_T("Pi"), M_PI);
    DefineConst(_T("PI"), M_PI);

    DefineFun(_T("bessel_j0"), bessel_J0);
    DefineFun(_T("bessel_j1"), bessel_J1);
    DefineFun(_T("bessel_jn"), bessel_Jn);
    DefineFun(_T("bessel_y0"), bessel_Y0);
    DefineFun(_T("bessel_y1"), bessel_Y1);
    DefineFun(_T("bessel_yn"), bessel_Yn);
    DefineFun(_T("beta"), beta);
    DefineFun(_T("erf"), erf);
    DefineFun(_T("erfc"), erfc);
    DefineFun(_T("erfz"), erfz);
    DefineFun(_T("erfq"), erfq);
    DefineFun(_T("gamma"), gamma);
    DefineFun(_T("gammaln"), gammaln);
    DefineFun(_T("hazard"), hazard);
}

QStringList MyParser::functionsList()
{
    QStringList l;
    l << "abs()"
      << "acos()"
      << "acosh()"
      << "asin()"
      << "asinh()"
      << "atan()";
    l << "atanh()"
      << "avg(,)"
      << "bessel_j0()"
      << "bessel_j1()"
      << "bessel_jn(,)";
    l << "bessel_y0()"
      << "bessel_y1()"
      << "bessel_yn(,)"
      << "beta(,)";
    l << "cos()"
      << "cosh()"
      << "erf()"
      << "erfc()"
      << "erfz()"
      << "erfq()";
    l << "exp()"
      << "gamma()"
      << "gammaln()"
      << "hazard()";
    l << "() ? () : ()"
      << "ln()"
      << "log()"
      << "log2()"
      << "min()"
      << "max()";
    l << "rint()"
      << "sign()"
      << "sin()"
      << "sinh()"
      << "sqrt()"
      << "tan()"
      << "tanh()";
    return l;
}

QString MyParser::explainFunction(int index)
{
    const char *blabla = "";
    switch (index) {
    case 0:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "abs(x):\n Absolute value of x.");
        break;

    case 1:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "acos(x):\n Inverse cos function.");
        break;

    case 2:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "acosh(x):\n Hyperbolic inverse cos function.");
        break;

    case 3:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "asin(x):\n Inverse sin function.");
        break;

    case 4:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "asinh(x):\n Hyperbolic inverse sin function.");
        break;
    case 5:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "atan(x):\n Inverse tan function.");
        break;
    case 6:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "atanh(x):\n  Hyperbolic inverse tan function.");
        break;
    case 7:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "avg(x,y,...):\n  Mean value of all arguments.");
        break;
    case 8:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_j0(x):\n  Regular cylindrical Bessel function of zeroth order, J_0(x).");
        break;
    case 9:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_j1(x):\n  Regular cylindrical Bessel function of first order, J_1(x).");
        break;
    case 10:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_jn(double x, int n):\n Regular cylindrical Bessel function of order n, "
                 "J_n(x).");
        break;
    case 11:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_y0(x):\n Irregular cylindrical Bessel function of zeroth order, Y_0(x), "
                 "for x>0.");
        break;
    case 12:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_y1(x):\n Irregular cylindrical Bessel function of first order, Y_1(x), "
                 "for x>0.");
        break;
    case 13:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "bessel_yn(double x, int n):\n Irregular cylindrical Bessel function of order n, "
                 "Y_n(x), for x>0.");
        break;
    case 14:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "beta(a,b):\n Computes the Beta Function, B(a,b) = Gamma(a)*Gamma(b)/Gamma(a+b) "
                 "for a > 0, b > 0.");
        break;
    case 15:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "cos(x):\n Calculate cosine.");
        break;
    case 16:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "cosh(x):\n Hyperbolic cos function.");
        break;
    case 17:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "erf(x):\n  The error function.");
        break;
    case 18:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "erfc(x):\n Complementary error function erfc(x) = 1 - erf(x).");
        break;
    case 19:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "erfz(x):\n The Gaussian probability density function Z(x).");
        break;
    case 20:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "erfq(x):\n The upper tail of the Gaussian probability function Q(x).");
        break;
    case 21:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "exp(x):\n Exponential function: e raised to the power of x.");
        break;
    case 22:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "gamma(x):\n Computes the Gamma function, subject to x not being a negative "
                 "integer.");
        break;
    case 23:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "gammaln(x):\n Computes the logarithm of the Gamma function, subject to x not a "
                 "being negative integer. For x<0, log(|Gamma(x)|) is returned.");
        break;
    case 24:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "hazard(x):\n Computes the hazard function for the normal distribution h(x) = "
                 "erfz(x)/erfq(x).");
        break;
    case 25:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "(e1)?(e2):(e3):\n if e1 then e2 else e3.");
        break;
    case 26:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "ln(x):\n Calculate natural logarithm log_e.");
        break;
    case 27:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "log(x):\n Calculate natural logarithm log_e, the same as ln(x).");
        break;
    case 28:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "log2(x):\n Calculate binary logarithm log_2.");
        break;
    case 29:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "min(x,y,...):\n Calculate minimum of all arguments.");
        break;
    case 30:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "max(x,y,...):\n Calculate maximum of all arguments.");
        break;
    case 31:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "rint(x):\n Round to nearest integer.");
        break;
    case 32:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "sign(x):\n Sign function: -1 if x<0; 1 if x>0.");
        break;
    case 33:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "sin(x):\n Calculate sine.");
        break;
    case 34:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "sinh(x):\n Hyperbolic sin function.");
        break;
    case 35:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "sqrt(x):\n Square root function.");
        break;
    case 36:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "tan(x):\n Calculate tangent function.");
        break;
    case 37:
        blabla = QT_TRANSLATE_NOOP("MuParserScripting", "tanh(x):\n Hyperbolic tan function.");
        break;
    }
    return QCoreApplication::translate("MuParserScripting", blabla);
}
