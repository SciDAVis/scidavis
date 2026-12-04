
add_library( fitRational0 SHARED "fitRational0.cpp" )
target_link_libraries( fitRational0 GSL::gsl $<$<NOT:$<C_COMPILER_ID:MSVC>>:m>)
