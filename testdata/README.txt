SciDAVis test data

test_data_dot.txt    - columns t, damped, envelope, sine, B_5000K, B_4000K, B_3000K (decimal DOT)
test_data_comma.txt  - the same data with decimal COMMA (for the import stage later)

How to look at the new defaults:
 1. File -> Import ASCII -> test_data_dot.txt (separator: Tab, first row = column names)
 2. Select columns "damped", "envelope", "sine" -> Graph -> Line (or the toolbar button).
    Expect: grid, colours black / orange-red / blue, thicker lines, ticks inside, top+right axes.
 3. Double-click the X axis title (or Format -> Axes -> Titles) and type, for example:
      Time $t$, s
    Y axis:   $x(t)=e^{-\gamma t}\cos(\omega t)$
    Plot title / legend:  $B_\lambda(T)=\frac{2hc^2}{\lambda^5}\frac{1}{e^{hc/\lambda kT}-1}$
 4. Second graph from B_5000K, B_4000K, B_3000K for a longer legend/colour sequence.

Stage 3 check: File -> Import ASCII -> test_data_comma.txt (decimal COMMA) must give the same
numbers as test_data_dot.txt (decimal DOT); the numbers in tables and on axes use a dot.
