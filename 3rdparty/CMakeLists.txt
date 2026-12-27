
set( CMAKE_AUTOMOC OFF )
set( CMAKE_AUTOUIC OFF )
set( CMAKE_AUTORCC OFF )

# minigzip: mini gzip implementation
add_library( minigzip STATIC "minigzip/minigzip.c" )
target_link_libraries( minigzip ZLIB::ZLIB )

# Qwt 6 for Qt 6 (MSYS2: mingw-w64-ucrt-x86_64-qwt-qt6)
find_library( QWT_LIBRARY NAMES qwt-qt6 qwt REQUIRED )
find_path( QWT_INCLUDE_DIR NAMES qwt_plot.h PATH_SUFFIXES qwt-qt6 qwt REQUIRED )
message( STATUS "Found Qwt: ${QWT_LIBRARY}, with include: ${QWT_INCLUDE_DIR}" )
add_library( Qwt::Qwt UNKNOWN IMPORTED GLOBAL )
set_target_properties( Qwt::Qwt PROPERTIES
  IMPORTED_LOCATION "${QWT_LIBRARY}"
  INTERFACE_INCLUDE_DIRECTORIES "${QWT_INCLUDE_DIR}" )

# QwtPlot3D
option( BUILD_QWTPLOT3D "Build QwtPlot3D using own code" OFF )

if( NOT BUILD_QWTPLOT3D )
  find_library ( QWTPLOT3D_LIBRARY
    NAMES qwtplot3d-qt6
    
  )
  if( NOT QWTPLOT3D_LIBRARY )
    set( BUILD_QWTPLOT3D ON CACHE BOOL "Build QwtPlot3D using own code" FORCE )
  endif()
endif()

if( NOT BUILD_QWTPLOT3D )
  find_path ( QWTPLOT3D_INCLUDE_DIR
    NAMES qwt3d_plot.h
    PATH_SUFFIXES qwtplot3d qwtplot3d-qt6
    REQUIRED
  )
  message( STATUS "Found QwtPlot3D: ${QWTPLOT3D_LIBRARY}, with include: ${QWTPLOT3D_INCLUDE_DIR}" )
else()
  # Build QwtPlot3D
  message( STATUS "QwtPlot3D: using own code" )
  add_subdirectory( qwtplot3d )
endif()

# liborigin
if( ORIGIN_IMPORT )
  find_package( PkgConfig )
  if( PkgConfig_FOUND )
    pkg_search_module( LIBORIGIN liborigin>=3.0.0 IMPORTED_TARGET GLOBAL )
  endif()
  if( NOT PkgConfig_FOUND OR NOT LIBORIGIN_FOUND )
    message( STATUS "liborigin: using own code" )
    add_subdirectory( liborigin )
  endif()
else()
  message( STATUS "liborigin not enabled" )
endif()

# MicroTeX: LaTeX in plot labels
add_subdirectory( microtex-build )
