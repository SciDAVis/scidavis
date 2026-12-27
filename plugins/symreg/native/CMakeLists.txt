# Native part of the symreg plugin: a plain C-ABI DLL (GSL only, no Qt, no libscidavis).
# Built either inside the SciDAVis tree (plugins/CMakeLists.txt) or on its own:
#   cmake -S plugins/symreg/native -B build-plugins/symreg -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release
#   cmake --build build-plugins/symreg
if( CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR )
  cmake_minimum_required( VERSION 3.16 )
  project( scidavis_symreg CXX )
  if( NOT CMAKE_BUILD_TYPE )
    set( CMAKE_BUILD_TYPE Release )
  endif()
endif()

if( NOT TARGET GSL::gsl )
  find_package( GSL REQUIRED )
endif()

add_library( scidavis_symreg SHARED
  scidavis_symreg.cpp
  scidavis_symreg.h
)

set_target_properties( scidavis_symreg PROPERTIES
  PREFIX ""
  AUTOMOC OFF
  AUTOUIC OFF
  AUTORCC OFF
  CXX_STANDARD 17
  CXX_STANDARD_REQUIRED ON
)

target_link_libraries( scidavis_symreg PRIVATE GSL::gsl GSL::gslcblas )

if( NOT MSVC )
  target_compile_options( scidavis_symreg PRIVATE -O3 -fno-math-errno )
endif()

# installed next to the plugin's plugin.json
if( WIN32 )
  install( TARGETS scidavis_symreg RUNTIME DESTINATION plugins/symreg )
else()
  install( TARGETS scidavis_symreg LIBRARY DESTINATION plugins/symreg )
endif()
