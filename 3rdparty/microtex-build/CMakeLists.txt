# MicroTeX (https://github.com/NanoMichael/MicroTeX, MIT): LaTeX math renderer, Qt backend.
# Only the library is built, from the submodule ../microtex; its runtime fonts (res) are copied next to scidavis.exe.
cmake_minimum_required( VERSION 3.16 )

set( MICROTEX_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../microtex" )
file( GLOB_RECURSE MICROTEX_SRCS CONFIGURE_DEPENDS "${MICROTEX_DIR}/src/*.cpp" )
# the samples and the backends for other toolkits are not ours
list( FILTER MICROTEX_SRCS EXCLUDE REGEX "/src/(samples|platform/(cairo|gdi_win|skia))/" )

find_package( PkgConfig REQUIRED )
pkg_check_modules( TINYXML2 REQUIRED IMPORTED_TARGET tinyxml2 )

add_library( microtex STATIC ${MICROTEX_SRCS} )
target_compile_definitions( microtex PUBLIC BUILD_QT )
target_include_directories( microtex PUBLIC "${MICROTEX_DIR}/src" )
target_compile_features( microtex PUBLIC cxx_std_17 )
target_compile_options( microtex PRIVATE -w )
target_link_libraries( microtex PUBLIC Qt6::Gui PkgConfig::TINYXML2 )
set_target_properties( microtex PROPERTIES AUTOMOC OFF AUTOUIC OFF AUTORCC OFF )
