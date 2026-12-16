# Rotonyx World SDK: the open side of Rotonyx World — the protocol library (C++), a small WebSocket hub and client,
# the Python SDK and examples. Apache-2.0. A world server and viewer link the C++ part; nothing here needs them.
cmake_minimum_required(VERSION 3.25)
project(rotonyx_world_sdk VERSION 0.2.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Included from another project (add_subdirectory): tests off unless asked for.
if(PROJECT_IS_TOP_LEVEL)
    option(RWSDK_BUILD_TESTS "Build the SDK tests (needs Catch2 v3)" ON)
else()
    option(RWSDK_BUILD_TESTS "Build the SDK tests (needs Catch2 v3)" OFF)
endif()

if(NOT TARGET fdm_warnings)
    add_library(fdm_warnings INTERFACE)
    target_compile_options(fdm_warnings INTERFACE -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wno-sign-conversion)
endif()

find_package(nlohmann_json 3.11 REQUIRED)
find_package(Threads REQUIRED)

# Protocol: messages, entity descriptions, binary pose and chunk frames. JSON and bytes only.
add_library(fdm_world_proto STATIC cpp/proto/src/WorldProtocol.cpp)
target_include_directories(fdm_world_proto PUBLIC cpp/proto/include)
target_link_libraries(fdm_world_proto PUBLIC nlohmann_json::nlohmann_json PRIVATE fdm_warnings)

# WebSocket: a multi-client hub (servers) and a client (participants), own code, poll-based, POSIX sockets.
add_library(fdm_world_ws STATIC cpp/ws/src/WsHub.cpp cpp/ws/src/WsClient.cpp cpp/ws/src/Net.cpp)
if(WIN32)
    target_link_libraries(fdm_world_ws PUBLIC ws2_32)
endif()
target_include_directories(fdm_world_ws PUBLIC cpp/ws/include)
target_link_libraries(fdm_world_ws PUBLIC Threads::Threads PRIVATE fdm_warnings)

if(RWSDK_BUILD_TESTS)
    enable_testing()
    find_package(Catch2 3 REQUIRED)
    add_executable(rwsdk_tests cpp/tests/test_world_proto.cpp)
    target_link_libraries(rwsdk_tests PRIVATE fdm_world_proto fdm_warnings Catch2::Catch2WithMain)
    include(Catch)
    catch_discover_tests(rwsdk_tests)
endif()
