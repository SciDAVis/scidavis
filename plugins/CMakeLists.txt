# Plugins shipped with SciDAVis. Each plugin is a folder plugins/<id>/ with plugin.json and its
# Python code; an optional native/ subfolder holds a DLL that can also be built on its own
# (see plugins/README.md). The program itself does not link to any of them.
option( BUILD_BUNDLED_PLUGINS "Build the native parts of the plugins in plugins/" ON )

if( BUILD_BUNDLED_PLUGINS )
  add_subdirectory( symreg/native )
endif()
